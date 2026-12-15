"""RAG 知识库构建脚本 (ingest)

把数据库中的保险产品逐一遍历,调用 app.rag 中封装好的 RAGPipeline,将各产品的
条款 PDF 解析、LLM 优化、切分后写入向量库(Milvus 子块)与 PostgreSQL(父块)。

流程:初始化 EmbeddingModel -> 初始化 Milvus VectorStore -> 初始化 Pipeline ->
通过 ProductService.list_products() 查询所有在售产品 -> 逐个调用
pipeline.ingest(product) 完成知识库构建。
RAGPipeline 内部对每个产品都是先删旧块再写新块,重复执行是安全的(幂等)。

运行前请将有权使用的条款 PDF 放入 backend/data/raw/kb/。

用法(在项目根目录下执行):
    python scripts/ingest_rag.py                        # 为所有在售(active)产品构建知识库
    python scripts/ingest_rag.py --product-id 1 --product-id 2   # 只为指定 id 的产品构建
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# 环境准备(必须在 import 任何 app.* 模块之前完成):
# 1. 把项目根目录加入 sys.path,保证从任意目录运行都能导入 app 包;
# 2. 先把 .env 加载进进程环境变量,DashScope/Milvus 等第三方 SDK 会直接从
#    os.environ 读取 DASHSCOPE_API_KEY / MILVUS_HOST 等配置。
# ---------------------------------------------------------------------------
APP_ROOT = Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from dotenv import load_dotenv

load_dotenv(APP_ROOT / ".env")

# Windows 下 asyncpg 依赖 SelectorEventLoop,与 app.main.py 中的处理保持一致
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# 强制 stdout/stderr 使用 UTF-8,避免 Windows 默认 GBK 控制台输出中文日志时出现编码异常。
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

# ---------------------------------------------------------------------------
# 业务模块导入: 脚本自行管理本次知识库构建使用的组件和生命周期。
# ---------------------------------------------------------------------------
from langchain_community.embeddings import DashScopeEmbeddings
from langchain_milvus import BM25BuiltInFunction, Milvus

from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.infra.database import AsyncSessionFactory, close_database
from app.modules.product.service import ProductService
from app.rag.pipeline import RAGPipeline

# 统一日志配置,保证 SQL 等第三方日志不刷屏
configure_logging(settings.logging.level)
logger = get_logger(__name__)


def build_components() -> tuple[Milvus, RAGPipeline]:
    """初始化 EmbeddingModel、Milvus VectorStore 与 RAG Pipeline

    与 app/__init__.py 中保持一致(同一 collection、同一 BM25 中文分词),
    VectorStore 的初始化和生命周期由调用方(本脚本)管理。
    """
    # 1.初始化向量模型
    embeddings = DashScopeEmbeddings(
        model="text-embedding-v4",
    )

    # 2.初始化 VectorStore,collection 不存在时会自动创建
    vector_store = Milvus(
        embedding_function=embeddings,
        collection_name="insurance_collection",
        builtin_function=BM25BuiltInFunction(
            analyzer_params={"type": "chinese"}
        ),
        vector_field=["dense", "sparse"],
        connection_args={"uri": settings.rag.milvus_url},
        auto_id=True,
    )

    # 3.初始化 Pipeline
    pipeline = RAGPipeline(vector_store)

    return vector_store, pipeline


async def list_products(product_ids: list[int] | None) -> list:
    """调用 ProductService.list_products 查询所有在售产品

    返回数据库 active 状态的产品列表;若传入了 product_ids,则只保留指定 id 的产品。
    """
    async with AsyncSessionFactory() as session:
        service = ProductService(session)
        products = await service.list_products()

    # 会话关闭后 ORM 对象已 detach,但 id/name/clause_name 等普通列在查询时已加载,
    # 可直接访问;本流程只用到这些标量字段,无需再访问懒加载关系。
    if product_ids:
        wanted = set(product_ids)
        products = [p for p in products if p.id in wanted]

    return products


async def ingest_rag(product_ids: list[int] | None) -> int:
    """知识库构建主体流程,返回退出码(0=成功,非0=存在失败)"""
    vector_store: Milvus | None = None
    pipeline: RAGPipeline | None = None
    failed_ids: list[int] = []

    try:
        # 1.初始化 EmbeddingModel / Milvus VectorStore / Pipeline
        vector_store, pipeline = build_components()

        # 2.查询所有产品
        products = await list_products(product_ids)
        if not products:
            logger.error("没有匹配到需要构建知识库的产品", product_ids=product_ids)
            return 1

        logger.info("开始构建 RAG 知识库", total=len(products))
        for index, product in enumerate(products, start=1):
            try:
                logger.info(
                    "开始构建",
                    index=index,
                    total=len(products),
                    product_id=product.id,
                    name=product.name,
                    clause=product.clause_name,
                )
                # 3.调用 Pipeline,完成该产品的知识库构建
                await pipeline.ingest(product)
                logger.info(
                    "知识库构建完成",
                    product_id=product.id,
                    name=product.name,
                )
            except Exception:
                # 单个产品失败不影响其它产品继续构建
                logger.exception(
                    "知识库构建失败,跳过该产品",
                    product_id=product.id,
                    name=product.name,
                )
                failed_ids.append(product.id)

        # 4.汇总结果
        if failed_ids:
            logger.error(
                "构建结束,存在失败产品",
                success=len(products) - len(failed_ids),
                failed=len(failed_ids),
                failed_ids=failed_ids,
            )
            return 1

        logger.info(
            "RAG 知识库全部构建完成",
            total=len(products),
        )
        return 0

    finally:
        # 5.释放资源: 本脚本创建的 Pipeline / VectorStore / 数据库连接池
        if pipeline is not None:
            pipeline.close()
        if vector_store is not None:
            vector_store.client.close()

        # 关闭应用运行期间可能创建的惰性 RAG 单例
        try:
            from app.rag import close_rag

            close_rag()
        except Exception:
            pass

        await close_database()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="构建保险产品条款的 RAG 知识库",
    )
    parser.add_argument(
        "--product-id",
        type=int,
        action="append",
        default=None,
        help="只构建指定 id 产品的知识库,可重复传入;不传则构建所有在售产品",
    )
    args = parser.parse_args()
    return asyncio.run(ingest_rag(args.product_id))


if __name__ == "__main__":
    raise SystemExit(main())
