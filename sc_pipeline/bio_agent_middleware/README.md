# Agent × 生信 中台 · Bio-AI Middleware

> **一句话定位**：一个**面向合成生物学 / 生信的 Agent 中台**——`agent_platform/`（领域无关的通用底座）沉淀可复用的 Agent Runtime 与能力中台（模型网关 / 工具注册 / 检索 / 治理），**生信分析是第一个被托管的领域应用 `apps/bioinf/`**。
>
> 本仓库采用「通用中台 + 领域应用」的同款分层：**平台层不认识任何领域业务词；换一个领域只需再写一个 `apps/<domain>` 装配包，平台侧零改动。**

---

## 1. 架构：中台 + 应用（单向依赖）

```
┌──────────────────────── 应用层 apps/ ─────────────────────────┐
│  apps/bioinf/       生信应用（首个领域租户）                    │
│    app.py            装配入口：3 步接入中台（工具/档案/流水线） │
│    runtime/pipeline  graph 工厂（planner·executor·summarizer）  │
│    capabilities/tools  scrna_analysis · knowledge_search        │
│    configs/apps/bioinf.yaml  应用档案（数据驱动）               │
└───────────────────────────┬───────────────────────────────────┘
                             │ 依赖方向：只允许 apps → agent_platform
┌────────────────────────────▼──── agent_platform（中台，领域无关）──┐
│ common/        config(可插拔LLM) · contracts(事件契约) · logging   │
│ capability/     tools(ToolSpec 注册表) · rag(本地 TF-IDF 检索)      │
│ runtime/        orchestrator(graph 注入 + 流式事件) · state        │
│ gateway/        model_gateway(可插拔 LLM + 降级)                   │
│ observability/  audit(Provenance 不可变审计)                       │
│ app_registry/   registry(应用档案 + 工具交叉校验 + 热加载)          │
└──────────────────────────────────────────────────────────────────┘
```

**三个依赖倒置点（中台化的技术关键）**：

- **graph 注入**：平台 `configure_runtime(graph_factory=...)` 收下图工厂，应用自己决定节点拓扑（生信为 ReAct 三节点）；平台 `runtime/orchestrator.py` 完全不认识 `planner/executor`。
- **工具注入**：平台只提供 `ToolSpec` 注册机制，生信工具由 `apps/bioinf/capabilities/tools/bioinf_tools.py` 声明并在装配期 `register_all` 注册。
- **应用注册表**：平台 `app_registry/` 扫描 `apps/*/configs/apps/*.yaml`，`bind_tools` 做能力交叉校验，防止应用档案与真实工具脱节。

---

## 2. 目录结构

```
bio_agent_middleware/
├── agent_platform/          # 中台（领域无关，可被任意应用复用）
│   ├── common/              # config / contracts / logging
│   ├── capability/          # tools(ToolSpec 注册表) / rag(检索)
│   ├── runtime/             # orchestrator(graph 注入) / state
│   ├── gateway/             # model_gateway(可插拔 LLM)
│   ├── observability/       # audit(Provenance 审计)
│   └── app_registry/        # registry(应用档案 + 校验)
├── apps/
│   └── bioinf/              # 生信应用（第一个租户）
│       ├── app.py           # 装配入口（3 步接入范式样板）
│       ├── configs/apps/bioinf.yaml
│       ├── capabilities/tools/
│       │   ├── bioinf_tools.py   # 生信工具声明（ToolSpec）
│       │   └── scanpy_tool.py    # scRNA-seq 标准分析（合成数据兜底）
│       ├── runtime/pipeline.py   # build_bioinf_graph（graph 工厂 + 节点）
│       └── data/knowledge_docs/  # 中台知识库 markdown
├── server.py                # Web 后端（Flask + SSE 流式）
├── static/index.html        # Web 前端控制台（原生，冷白+深海军蓝）
├── main.py                  # CLI 统一入口
└── runs/                    # 产物 + provenance 审计日志
```

---

## 3. 快速开始

```bash
# 环境：复用 sc_pipeline/venv（已含 scanpy / langgraph / flask / sklearn / pyyaml）
cd sc_pipeline/bio_agent_middleware
../venv/Scripts/python -m pip install -r requirements.txt   # 若依赖不全

# CLI（无需任何 API key，默认 rule 模式）
../venv/Scripts/python main.py "分析单细胞测序数据"
../venv/Scripts/python main.py "检索合成生物学中台架构怎么做"
# 复合目标会被 planner 自动拆成多个工具调用：
../venv/Scripts/python main.py "分析单细胞测序数据并检索合成生物学中台架构"

# Web 控制台（默认 127.0.0.1:8781）
../venv/Scripts/python server.py
# 浏览器打开 http://127.0.0.1:8781
```

**可插拔 LLM**：默认 `rule` 模式（本地规则规划器，零外部依赖即可完整运行）；设置
环境变量 `DEEPSEEK_API_KEY` 后自动切换到真实 LLM 模式（DeepSeek，数据不出域），
对应报告里「本地/私有 LLM」治理主张。`apps/bioinf/configs/apps/bioinf.yaml` 的
`model_policy.prefer_local: true` 即该主张的档案化表达。

---

## 4. 生信工具现状

| 工具 | 说明 | 状态 |
|---|---|---|
| `scrna_analysis` | scRNA-seq 标准分析：QC→normalize→HVG→PCA→leiden→UMAP→marker→基于 PBMC marker 自动注释，输出 h5ad/UMAP 图/marker 表/HTML 报告 | ✅ 可跑（合成数据兜底，内嵌真实 PBMC marker 符号；真实 10x 下载受限时自动回退） |
| `knowledge_search` | 中台知识库检索（本地 TF-IDF，无需大模型权重） | ✅ 可跑 |

**诚实口径**：真实 10x PBMC 3k 在受限网络下不稳定，脚本内置同结构合成数据兜底，
报告与产物均明确标注数据模式，不冒充真实数据。日后接 BGE-M3 + Milvus 只需替换
`agent_platform/capability/rag/retriever.py` 的 `search` 实现，接口不变。

---

## 5. 治理（对齐报告「可追溯性」要求）

每次运行写出 `runs/provenance_<时间戳>.jsonl` 不可变审计日志（工具名、参数、输入/输出
哈希、状态、时间戳），遵循 append-only 的审计理念。Web 控制台
「治理审计 · Provenance」卡片可展开查看明细。

---

## 6. 如何新增一个领域 app

1. 复制 `apps/bioinf/` 为 `apps/<domain>/`，改 `app.py` 的 `APP_ID` 与工具声明；
2. 在 `apps/<domain>/capabilities/tools/` 写新的 `ToolSpec`；
3. 在 `apps/<domain>/configs/apps/<domain>.yaml` 写应用档案（`allowed_tools` 等）；
4. `app.py` 的 `install()` 四步（注册工具 / 应用档案 / 运行时 graph）即可——平台侧零改动。
   这正是「平台零改动、领域应用可插拔」的同款范式。

---

## 7. 能力边界与后续

- 已覆盖：生信分析流程（`scanpy_tool.py`）、工具调用、任务编排、本地 RAG 检索、可插拔 LLM、provenance 审计。
- 尚未实现：LIMS / 研发系统对接、向量库与大模型权重接入（当前 RAG 为本地 TF-IDF）、算力调度。
- 说明：本项目使用 ML/DL 从生物数据构建判别/预测模型，不涉及从零训练大模型。
