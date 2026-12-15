# Policy Copilot

Policy Copilot 是一个面向保险咨询场景的 AI Agent 实践项目。项目围绕保险产品推荐、条款问答和理赔咨询，组合了 LangGraph 工作流、工具调用、RAG 检索、会话持久化和 React 前端。

> 本项目为个人学习与工程实践项目，产品、条款及业务数据仅用于技术演示，不构成保险、法律或医疗建议。

## 核心能力

- **Agent 工作流**：使用 LangGraph 定义意图路由、保险顾问、理赔问答、闲聊、人工转接和兜底分支。
- **工具调用**：支持候选产品查询、条款 RAG 检索和保险方案保存。
- **混合 RAG**：使用 MinerU 解析 PDF，DeepSeek 规范 Markdown，父子分块后写入 Milvus，并结合稠密检索、BM25 和重排模型召回，父块保存在 PostgreSQL。
- **会话记忆**：通过 `AsyncPostgresSaver` 持久化 LangGraph 对话状态，支持会话列表、重命名、历史消息和删除。
- **前端演示**：React + TypeScript + Ant Design 提供产品浏览、智能顾问对话和演示投保流程。
- **本地基础设施**：Docker Compose 编排 PostgreSQL、Milvus、etcd、MinIO 和 Attu。

## 架构

```text
React Web
   |
FastAPI
   |-- Product / Insurance Plan APIs
   |-- Chat + Chat Thread APIs
   |-- LangGraph Insurance Advisor
        |-- Product query tool
        |-- Clause retrieval tool -> Milvus + PostgreSQL parent chunks
        |-- Plan persistence tool
   |
PostgreSQL <-> LangGraph AsyncPostgresSaver
```

## 目录结构

```text
policy-copilot/
|-- backend/            FastAPI、LangGraph、RAG 和数据访问
|-- frontend/           React + Vite + Ant Design 前端
|-- deploy/             PostgreSQL 初始化、Milvus 配置与 Compose
|-- README.md
`-- .gitignore
```

## 本地启动

### 1. 准备环境

- Python 3.11+
- `uv`
- Node.js 20+
- Docker Desktop
- DeepSeek、DashScope 和 MinerU 的可用凭据

复制本地配置模板：

```powershell
Copy-Item backend\.env.example backend\.env
Copy-Item deploy\.env.example deploy\.env
Copy-Item deploy\milvus\user.yaml.example deploy\milvus\user.yaml
```

然后填写 `backend\.env` 和 `deploy\milvus\user.yaml` 中的真实 API Key。`backend\.env` 与 `deploy\milvus\user.yaml` 已被 `.gitignore` 忽略，不会提交。

### 2. 启动基础设施

```powershell
docker compose -f deploy\docker-compose.yml up -d
```

本地服务：

- PostgreSQL：`127.0.0.1:5432`
- Milvus：`127.0.0.1:19530`
- Attu：<http://127.0.0.1:3000>
- MinIO Console：<http://127.0.0.1:9001>

### 3. 启动后端

```powershell
Set-Location backend
uv sync
uv run uvicorn app.main:app --host 127.0.0.1 --port 8001
```

接口文档：<http://127.0.0.1:8001/docs>

### 4. 构建条款知识库

将有权使用的条款 PDF 放入 `backend\data\raw\kb\`，文件名需与数据库 `products.clause_name` 一致，然后执行：

```powershell
uv run python scripts/ingest_rag.py
```

原始 PDF 目录已忽略，仓库不附带保险公司文档。详细说明见 `backend/data/README.md`。

### 5. 启动前端

```powershell
Set-Location frontend
npm ci
npm run dev
```

访问 <http://127.0.0.1:5173>。当前演示账号为 `demo / demo123`，仅用于本地界面演示。

## 配置说明

| 变量 | 用途 |
| --- | --- |
| `DEEPSEEK_API_KEY` | 意图识别、保险顾问和理赔 Agent |
| `CHAT_MODEL` | LangChain 对话模型名称 |
| `DASHSCOPE_API_KEY` | DashScope Embedding 与 Milvus 重排 |
| `MINERU_TOKEN` | 条款 PDF 解析 |
| `DB_*` | PostgreSQL 连接与会话记忆 |
| `MILVUS_*` | 向量检索服务地址 |

## 说明与限制

- 当前登录和支付流程是前端演示实现，`x-user-id` 请求头仅用于本地演示，不应直接用于生产鉴权。
- 项目依赖外部模型、MinerU、Milvus 和 PostgreSQL，完整问答需要先启动基础设施并构建知识库。
- 上传或使用保险条款 PDF 前，请确认拥有相应使用和存储权限。
