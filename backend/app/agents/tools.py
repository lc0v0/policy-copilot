from langchain.tools import ToolRuntime, tool

from app.agents.schemas import InsuranceAgentContext
from app.infra.database import AsyncSessionFactory

from app.modules.insurance_plan.schemas import InsurancePlanCreate
from app.modules.insurance_plan.service import InsurancePlanService

@tool
async def save_insurance_plan(
    plan: InsurancePlanCreate,
    runtime: ToolRuntime[InsuranceAgentContext],
) -> dict[str, str]:
    """
    保存当前用户的保险推荐方案。
    当你查询完候选产品后，根据用户画像、候选产品生成保险组合方案，保存到数据库
    """

    async with AsyncSessionFactory() as session:
        service = InsurancePlanService(session)
        plan_id = await service.create_plan(
            user_id=runtime.context.user_id,
            data=plan,
        )

    return {
        "plan_id": str(plan_id),
        "message": "保险方案保存成功",
    }


@tool
async def query_candidate_products(
    runtime: ToolRuntime[InsuranceAgentContext],
) -> dict:
    """
    查询候选保险产品列表。
    返回候选的保险产品信息，供AI顾问为用户推荐合适的保险组合。
    不需要传入user_id参数，系统会自动从上下文中获取。
    """
    from app.modules.product.service import ProductService

    async with AsyncSessionFactory() as session:
        service = ProductService(session)
        products = await service.list_products()

    return {
        "products": [
            {
                "id": p.id,
                "name": p.name,
                "category": p.category,
                "min_premium": str(p.min_premium) if p.min_premium else None,
            }
            for p in products
        ],
        "message": f"查询成功，共{len(products)}款产品",
    }


@tool
async def query_product_clause(
        query: str,
        product_id: int,
) -> str:
    """查询指定保险产品的条款内容。

    Args:
        query: 需要从保险条款中查询的问题。
        product_id: 保险产品ID。
    """
    from app.rag import get_retriever

    chunks = await get_retriever().retrieve(query, 5, product_id)
    if not chunks:
        return "没有查询到相关保险条款。"

    return "\n\n".join(
        f"章节：{' > '.join(chunk.section_path)}\n"
        f"内容：{chunk.content}"
        for chunk in chunks
    )
