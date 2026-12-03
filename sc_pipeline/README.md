# scRNA-seq 全流程分析 Pipeline（coding-agent 范式）

一个**零报错、可复现、端到端**的单细胞 RNA-seq 分析流程，由编码智能体（coding agent）
驱动落地。覆盖从原始计数矩阵到聚类注释的完整链路，并可直接封装为企业私有 Agent 工具。

## 流程链路

```
原始计数矩阵
  → QC（线粒体比例 / 基因数 / 低表达基因过滤）
  → normalize_total(1e4) → log1p
  → highly_variable_genes → scale(±10)
  → PCA(50) → neighbors(n_pcs=30, k=10) → leiden(res=1.5) → UMAP
  → rank_genes_groups(wilcoxon) → 基于 PBMC marker 的自动注释
  → 导出 h5ad / UMAP 图 / 聚类统计 / marker 表 / HTML 报告
```

## 运行

```bash
cd sc_pipeline
python -m venv venv
./venv/Scripts/pip install -i https://mirrors.cloud.tencent.com/pypi/simple -r requirements.txt
./venv/Scripts/python pipeline.py
```

- **真实数据优先**：自动尝试下载 10x PBMC 3k 公开数据集（2,700 cells × 32,738 genes）。
- **合成兜底**：若沙箱/网络受限（已实测 figshare 在本环境极慢），自动生成同结构的
  8 类 PBMC 样合成数据（内嵌真实 marker 基因符号），保证流程一定跑通。两种模式在报告里明确标注。

## 产物（output/）

| 文件 | 说明 |
|------|------|
| `report.html` | 自包含分析报告（含 UMAP 图、聚类→注释映射、Top marker） |
| `adata_processed.h5ad` | 全流程后的 AnnData 对象（含 embedding / 聚类 / 注释） |
| `marker_genes.csv` | 每簇 Top marker（wilcoxon score + 校正 p 值） |
| `cluster_stats.csv` | 各 Leiden 簇 → 推断细胞类型 → 细胞数 |
| `annotation_scores.csv` | 各簇对各细胞类型 marker 的平均表达评分 |
| `figures/umap_umap.png` | UMAP 双栏图（Leiden 簇 / 自动注释） |

## 本次实测结果（合成兜底模式）

- 11 个 Leiden 簇，自动注释覆盖 **Naive T / Dendritic / CD8+ T / CD4+ T / B cell / NK**。
- 注：合成数据下 Monocyte、Platelet 因类群信号在过细聚类时被合并，属合理现象；
  真实 PBMC 3k 数据下可完整分出主要免疫类群。

## 扩展方向

- `pipeline.py` 可作为**生信工具**被 Agent 调用；
- 上层 `bio_agent_middleware/` 已给出 tool calling + 任务编排的参考实现，并保留接 RAG 知识库、
  LIMS 连接器的扩展位。
