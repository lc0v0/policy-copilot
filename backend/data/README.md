# Local Knowledge Base

本目录用于放置有权使用的保险条款 PDF，原始文档不会提交到仓库。

构建 RAG 知识库前：

1. 将条款 PDF 放入 `backend/data/raw/kb/`。
2. 确认文件名与 PostgreSQL 表 `products.clause_name` 中的名称一致。
3. 在 `backend` 目录执行 `uv run python scripts/ingest_rag.py`。

`backend/data/raw/` 已加入 `.gitignore`。
