# 🧬 Bioinformatics Cell Analysis: scRNA-seq Pipeline & Agent Middleware

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![scanpy](https://img.shields.io/badge/scanpy-1.12.5-green.svg)](https://scanpy.readthedocs.io/)
[![LangGraph](https://img.shields.io/badge/LangGraph-agent%20runtime-purple.svg)](https://langchain-ai.github.io/langgraph/)

> An end-to-end single-cell RNA-seq analysis pipeline, plus a general-purpose agent middleware that hosts it as a tool.

[🇨🇳 中文](README.md) ｜ 🇺🇸 English

---

## 📌 Overview

This repository has two layers. Both run standalone and can be reused as engineering prototypes:

| Layer | Location | Responsibility |
|---|---|---|
| 🧪 Analysis pipeline | `sc_pipeline/` | Complete single-cell workflow from raw count matrix to clustering, marker genes and automatic annotation; exports h5ad, figures, tables and an HTML report |
| 🤖 Agent middleware | `sc_pipeline/bio_agent_middleware/` | Domain-agnostic base (tool registry, RAG retrieval, graph orchestration, model gateway, audit) plus the `apps/bioinf/` domain app |

Dependencies point in one direction only: `apps/* → agent_platform`. The platform layer contains no domain vocabulary; adding a new domain only requires another app assembly package, with zero changes to the platform.

## ✨ Key Features

- 🧬 **End-to-end scRNA-seq analysis**: QC → normalization → highly variable genes → scaling → PCA → neighbor graph → Leiden clustering → UMAP → Wilcoxon marker genes → PBMC-marker-based automatic annotation.
- 🔄 **Real data first, synthetic fallback**: tries to download the public 10x PBMC 3k dataset; when the network is restricted it generates structurally identical synthetic data, and the data mode is explicitly labeled in reports and artifacts.
- 🧩 **Tool calling**: `scrna_analysis` and `knowledge_search` are declared as `ToolSpec` objects with argument schemas and permission labels.
- 🧠 **Graph orchestration**: a three-node LangGraph (planner → executor → summarizer); the app injects the graph factory while the platform only executes it and dispatches streaming events.
- 📚 **Local RAG**: TF-IDF-based knowledge retrieval that runs without model weights.
- 🔐 **Pluggable LLM**: the default `rule` mode has no external dependencies; setting `DEEPSEEK_API_KEY` switches to a real LLM.
- 📜 **Immutable audit**: every run writes `runs/provenance_<timestamp>.jsonl` with tools, arguments, input/output hashes and status.
- 🖥️ **Two entry points**: CLI and a Flask + SSE web console.

## 🔬 Analysis Workflow

```text
Raw count matrix
  → QC (mitochondrial fraction / gene counts / low-expression filtering)
  → normalize_total(1e4) → log1p
  → highly_variable_genes → scale(±10)
  → PCA(50) → neighbors(n_pcs=30, k=10) → leiden(res=1.5) → UMAP
  → rank_genes_groups(wilcoxon) → PBMC-marker-based automatic annotation
  → export h5ad / UMAP figure / cluster stats / marker table / HTML report
```

## 🏗️ Middleware Architecture

```text
apps/bioinf/                 Domain app: tools / app profile / graph factory
        │  one-way dependency
        ▼
agent_platform/              Domain-agnostic base
├── common/                  Config / event contracts / logging
├── capability/              Tool registry / local retrieval
├── runtime/                 Graph injection / orchestration / state
├── gateway/                 Pluggable LLM gateway
├── observability/           Provenance audit
└── app_registry/            App profiles and tool cross-validation
```

Three inversion-of-control points: graph injection, tool injection and the app registry.

## 🚀 Quick Start

### 1️⃣ Environment

```bash
cd sc_pipeline
python -m venv venv
# Windows
./venv/Scripts/pip install -r requirements.txt
# Additional dependencies for the middleware
./venv/Scripts/pip install -r bio_agent_middleware/requirements.txt
```

### 2️⃣ Run the scRNA-seq pipeline

```bash
./venv/Scripts/python pipeline.py
```

Artifacts are written to `sc_pipeline/output/`.

### 3️⃣ Run the agent middleware (CLI)

```bash
cd sc_pipeline/bio_agent_middleware
../venv/Scripts/python main.py "分析单细胞测序数据"
../venv/Scripts/python main.py "检索合成生物学中台架构怎么做"
```

### 4️⃣ Run the web console

```bash
../venv/Scripts/python server.py
# Open http://127.0.0.1:8781 in a browser
```

> 💡 Without `DEEPSEEK_API_KEY` the local rule-based planner is used by default, so everything runs without an external API.

## 📂 Repository Layout

```text
.
├── README.md                       This file (Chinese)
├── README.en.md                    English version
├── LICENSE                         MIT license
└── sc_pipeline/
    ├── pipeline.py                 Main scRNA-seq workflow
    ├── requirements.txt            Pipeline dependencies
    ├── output/                     Example artifacts (CSV / figures / HTML report)
    └── bio_agent_middleware/
        ├── main.py                 CLI entry point
        ├── server.py               Web backend (Flask + SSE)
        ├── static/index.html       Web console
        ├── requirements.txt        Middleware dependencies
        ├── agent_platform/         Generic middleware base
        ├── apps/bioinf/            Bioinformatics domain app
        └── runs/                   Provenance audit logs
```

## 📊 Example Artifacts

| File | Description |
|---|---|
| `output/report.html` | Self-contained analysis report (UMAP figure, cluster→annotation mapping, top markers) |
| `output/marker_genes.csv` | Top marker genes per cluster (Wilcoxon score + adjusted p-value) |
| `output/cluster_stats.csv` | Leiden cluster → inferred cell type → cell count |
| `output/annotation_scores.csv` | Mean marker expression score per cluster and cell type |
| `output/figures/umap_umap.png` | Two-panel UMAP figure (Leiden clusters / automatic annotation) |

> ⚠️ Generated `.h5ad` data files are large and are not tracked in this repository. Run the commands above to regenerate them.

## 🔐 Data and Privacy

- 🧪 Reports generated in synthetic-fallback mode explicitly label the data source; they never present synthetic data as real data.
- 🔑 `DEEPSEEK_API_KEY` is read only from an environment variable; no secrets are stored in this repository.
- 📦 Virtual environments, caches, logs and large data files are excluded via `.gitignore`.

## 👥 Contributors

- [skywalkerqqq](https://github.com/skywalkerqqq)

## 📄 License

[MIT](LICENSE) © skywalkerqqq
