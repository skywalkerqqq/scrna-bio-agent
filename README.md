# 🧬 生信细胞分析：scRNA-seq 流程与 Agent 中台

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![scanpy](https://img.shields.io/badge/scanpy-1.12.5-green.svg)](https://scanpy.readthedocs.io/)
[![LangGraph](https://img.shields.io/badge/LangGraph-agent%20runtime-purple.svg)](https://langchain-ai.github.io/langgraph/)

> 单细胞 RNA-seq 端到端分析流程，以及一套把它作为工具托管起来的通用 Agent 中台原型。

🇨🇳 中文 ｜ [🇺🇸 English](README.en.md)

---

## 📌 项目概览

本项目包含两层，可直接运行，也可作为工程原型复用：

| 层 | 位置 | 职责 |
|---|---|---|
| 🧪 分析流程 | `sc_pipeline/` | 从原始计数矩阵到聚类、marker 基因与自动注释的完整单细胞分析，导出 h5ad、图表、表格与 HTML 报告 |
| 🤖 Agent 中台 | `sc_pipeline/bio_agent_middleware/` | 领域无关的通用底座（工具注册、RAG 检索、图编排、模型网关、审计）+ 生信应用 `apps/bioinf/` |

中台与应用的依赖方向是单向的：`apps/* → agent_platform`。平台层不包含任何领域业务词，新增一个领域只需再写一个应用装配包，平台侧零改动。

## ✨ 核心能力

- 🧬 **端到端单细胞分析**：QC → 归一化 → 高变基因 → 缩放 → PCA → 近邻图 → Leiden 聚类 → UMAP → Wilcoxon marker → 基于 PBMC marker 的自动注释。
- 🔄 **真实数据优先、合成数据兜底**：优先下载 10x PBMC 3k 公开数据集；网络受限时自动生成同结构合成数据，报告与产物中明确标注数据模式。
- 🧩 **工具调用**：`scrna_analysis` 与 `knowledge_search` 以 `ToolSpec` 声明并注册，支持参数 schema 与权限标注。
- 🧠 **图编排**：planner → executor → summarizer 三节点 LangGraph，由应用层注入 graph 工厂，平台只负责执行与流式事件派发。
- 📚 **本地 RAG**：基于 TF-IDF 的知识库检索，无需大模型权重即可运行。
- 🔐 **可插拔 LLM**：默认 `rule` 模式零外部依赖；设置 `DEEPSEEK_API_KEY` 后切换到真实 LLM 模式。
- 📜 **不可变审计**：每次运行写出 `runs/provenance_<时间戳>.jsonl`，记录工具、参数、输入/输出哈希与状态。
- 🖥️ **双入口**：CLI 与 Flask + SSE Web 控制台。

## 🔬 分析流程

```text
原始计数矩阵
  → QC（线粒体比例 / 基因数 / 低表达基因过滤）
  → normalize_total(1e4) → log1p
  → highly_variable_genes → scale(±10)
  → PCA(50) → neighbors(n_pcs=30, k=10) → leiden(res=1.5) → UMAP
  → rank_genes_groups(wilcoxon) → 基于 PBMC marker 的自动注释
  → 导出 h5ad / UMAP 图 / 聚类统计 / marker 表 / HTML 报告
```

## 🏗️ 中台架构

```text
apps/bioinf/                 领域应用：工具 / 应用档案 / graph 工厂
        │  单向依赖
        ▼
agent_platform/              领域无关的通用底座
├── common/                  配置 / 事件契约 / 日志
├── capability/              工具注册 / 本地检索
├── runtime/                 图注入 / 编排 / 状态
├── gateway/                 可插拔 LLM 网关
├── observability/           Provenance 审计
└── app_registry/            应用档案与工具交叉校验
```

三个依赖倒置点：graph 注入、工具注入、应用注册表。

## 🚀 快速开始

### 1️⃣ 环境

```bash
cd sc_pipeline
python -m venv venv
# Windows
./venv/Scripts/pip install -r requirements.txt
# 中台需要额外依赖
./venv/Scripts/pip install -r bio_agent_middleware/requirements.txt
```

### 2️⃣ 运行单细胞分析流程

```bash
./venv/Scripts/python pipeline.py
```

产物写入 `sc_pipeline/output/`。

### 3️⃣ 运行 Agent 中台（CLI）

```bash
cd sc_pipeline/bio_agent_middleware
../venv/Scripts/python main.py "分析单细胞测序数据"
../venv/Scripts/python main.py "检索合成生物学中台架构怎么做"
```

### 4️⃣ 运行 Web 控制台

```bash
../venv/Scripts/python server.py
# 浏览器打开 http://127.0.0.1:8781
```

> 💡 不设置 `DEEPSEEK_API_KEY` 时默认使用本地规则规划器，即可完整运行，无需外部 API。

## 📂 目录结构

```text
.
├── README.md                       本文件（中文）
├── README.en.md                    英文版本
├── LICENSE                         MIT 许可证
└── sc_pipeline/
    ├── pipeline.py                 单细胞分析主流程
    ├── requirements.txt            分析流程依赖
    ├── output/                     示例产物（CSV / 图 / HTML 报告）
    └── bio_agent_middleware/
        ├── main.py                 CLI 入口
        ├── server.py               Web 后端（Flask + SSE）
        ├── static/index.html       Web 控制台
        ├── requirements.txt        中台依赖
        ├── agent_platform/         通用中台底座
        ├── apps/bioinf/            生信领域应用
        └── runs/                   Provenance 审计日志
```

## 📊 示例产物

| 文件 | 说明 |
|---|---|
| `output/report.html` | 自包含分析报告（含 UMAP 图、聚类→注释映射、Top marker） |
| `output/marker_genes.csv` | 每簇 Top marker（Wilcoxon score + 校正 p 值） |
| `output/cluster_stats.csv` | Leiden 簇 → 推断细胞类型 → 细胞数 |
| `output/annotation_scores.csv` | 各簇对各细胞类型 marker 的平均表达评分 |
| `output/figures/umap_umap.png` | UMAP 双栏图（Leiden 簇 / 自动注释） |

> ⚠️ 生成的 `.h5ad` 数据文件体积较大，未纳入仓库；运行上述命令即可重新生成。

## 🔐 数据与隐私

- 🧪 合成数据兜底模式生成的报告会明确标注数据来源，不冒充真实数据。
- 🔑 `DEEPSEEK_API_KEY` 仅通过环境变量读取，仓库中不含任何密钥。
- 📦 虚拟环境、缓存、日志与大数据文件均通过 `.gitignore` 排除。

## 👥 Contributors

- [skywalkerqqq](https://github.com/skywalkerqqq)

## 📄 License

[MIT](LICENSE) © skywalkerqqq
