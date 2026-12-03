#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
单细胞 RNA-seq 全流程分析 pipeline（coding-agent 范式）
作者: skywalkerqqq
流程: 原始矩阵 -> QC -> 归一化 -> HVG -> 缩放 -> PCA -> 近邻图 -> leiden 聚类
      -> UMAP -> marker 基因 -> 基础自动注释 -> 导出 h5ad / 图表 / 表格 / HTML 报告

数据: 默认加载 10x PBMC 3k 公开数据集；若网络不可用，自动生成
      同结构的合成 scRNA-seq 数据，保证流程端到端可跑通。
"""
import os
import warnings
import base64
from datetime import datetime

import numpy as np
import pandas as pd
import scanpy as sc

warnings.filterwarnings("ignore")
sc.settings.verbosity = 1
sc.settings.seed = 0

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "output")
FIG = os.path.join(OUT, "figures")
os.makedirs(FIG, exist_ok=True)
sc.settings.figdir = FIG
sc.settings.dpi = 120

DATA_MODE = "unknown"


# ---------------------------------------------------------------------------
# 1. 数据加载（真实优先，合成兜底）
# ---------------------------------------------------------------------------
def load_data():
    global DATA_MODE
    import socket
    try:
        socket.setdefaulttimeout(25)  # 沙箱网络受限时快速回退，避免长跑卡死
        adata = sc.datasets.pbmc3k()
        DATA_MODE = "real · 10x PBMC 3k (public, 2,700 cells x 32,738 genes)"
        return adata
    except Exception as e:  # noqa: BLE001
        print(f"[warn] 真实数据不可用，改用合成数据: {e}")
        return synthetic_pbmc()
    finally:
        socket.setdefaulttimeout(None)


def synthetic_pbmc():
    """构造与真实 scRNA-seq 同结构的合成数据：8 个 PBMC 样细胞类群（内嵌真实 marker
    基因符号）+ 技术噪声 + 线粒体基因，使自动注释逻辑可真实生效。"""
    global DATA_MODE
    DATA_MODE = "synthetic · demo fallback (8 PBMC-like clusters, 2,700 cells x 3,000 genes)"
    rng = np.random.default_rng(0)
    cell_types_list = list(PBMC_MARKERS.keys())  # 8 种 PBMC 细胞类型
    n_clusters = len(cell_types_list)
    n_cells, n_genes = 2700, 3000

    # 基因名：先放真实 marker 符号 + 30 个线粒体基因，其余用 Gene_X 补齐
    all_markers = sorted({g for gs in PBMC_MARKERS.values() for g in gs})
    mito = [f"MT-{i}" for i in range(30)]
    special = all_markers + mito
    gene_x_start = len(special)
    genes = special + [f"Gene_{i}" for i in range(n_genes - gene_x_start)]
    while len(genes) < n_genes:
        genes.append(f"Gene_{len(genes)}")

    per = n_cells // n_clusters + 1
    cell_labels = np.repeat(np.arange(n_clusters), per)[:n_cells]

    # 低背景噪声 + 强 marker/私有基因块，保证 8 个类群清晰可分
    log_expr = rng.normal(0, 0.5, size=(n_cells, n_genes))
    block = 30
    for c in range(n_clusters):
        ct = cell_types_list[c]
        for m in PBMC_MARKERS[ct]:
            idx = genes.index(m)
            log_expr[cell_labels == c, idx] += rng.uniform(5.0, 7.0)
        start = gene_x_start + c * block
        log_expr[cell_labels == c, start:start + block] += rng.uniform(5.0, 7.0)

    mito_idx = [i for i, g in enumerate(genes) if g.startswith("MT-")]
    stressed = rng.random(n_cells) < 0.15
    for i in mito_idx:
        log_expr[stressed, i] += rng.uniform(1.5, 3.0)

    lib = rng.lognormal(0, 0.3, size=n_cells)
    mu = np.clip(np.exp(log_expr) * lib[:, None], 0, 1e6)
    counts = rng.poisson(mu)
    drop = rng.random(counts.shape) < (1 / (1 + mu / 0.5)) * 0.6
    counts[drop] = 0

    from scipy.sparse import csr_matrix
    adata = sc.AnnData(csr_matrix(counts.astype("float32")))
    adata.var_names = genes
    adata.obs["cell_type_true"] = [cell_types_list[c] for c in cell_labels]
    adata.obs["stressed"] = stressed
    return adata


# ---------------------------------------------------------------------------
# 2. QC（线粒体比例 / 双细胞 / 低质量细胞 & 基因过滤）
# ---------------------------------------------------------------------------
def qc(adata):
    adata.var["mt"] = adata.var_names.str.startswith("MT-")
    sc.pp.calculate_qc_metrics(adata, qc_vars=["mt"], inplace=True)

    if DATA_MODE.startswith("real"):
        adata = adata[adata.obs["pct_counts_mt"] < 5, :].copy()
        adata = adata[adata.obs["n_genes_by_counts"] < 2500, :].copy()
        adata = adata[adata.obs["n_genes_by_counts"] > 200, :].copy()
        sc.pp.filter_genes(adata, min_cells=3)
    else:
        adata = adata[adata.obs["pct_counts_mt"] < 12, :].copy()
        adata = adata[adata.obs["n_genes_by_counts"] > 100, :].copy()
        sc.pp.filter_genes(adata, min_cells=3)
    return adata


# ---------------------------------------------------------------------------
# 3. 归一化 / 对数化 / HVG / 缩放 / PCA
# ---------------------------------------------------------------------------
def preprocess(adata):
    sc.pp.normalize_total(adata, target_sum=1e4)
    sc.pp.log1p(adata)
    adata.raw = adata.copy()  # 注释阶段用 log1p 表达量
    sc.pp.highly_variable_genes(adata, min_mean=0.0125, max_mean=3, min_disp=0.5)
    sc.pp.scale(adata, max_value=10)
    sc.tl.pca(adata, n_comps=50, svd_solver="arpack")
    return adata


# ---------------------------------------------------------------------------
# 4. 近邻图 / leiden 聚类 / UMAP
# ---------------------------------------------------------------------------
def cluster(adata, resolution=0.6):
    sc.pp.neighbors(adata, n_pcs=30, n_neighbors=10)
    sc.tl.leiden(adata, resolution=resolution, random_state=0)
    sc.tl.umap(adata)
    return adata


# ---------------------------------------------------------------------------
# 5. marker 基因（Wilcoxon）
# ---------------------------------------------------------------------------
def markers(adata, n_genes=5):
    sc.tl.rank_genes_groups(adata, "leiden", method="wilcoxon")
    rows = []
    for cl in adata.obs["leiden"].cat.categories:
        names = adata.uns["rank_genes_groups"]["names"][cl][:n_genes]
        scores = adata.uns["rank_genes_groups"]["scores"][cl][:n_genes]
        pvals = adata.uns["rank_genes_groups"]["pvals_adj"][cl][:n_genes]
        for g, s, p in zip(names, scores, pvals):
            rows.append({"cluster": cl, "gene": g, "score": round(float(s), 3),
                         "padj": float(f"{p:.2e}")})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 6. 基础自动注释（基于已知 PBMC marker 的 log 表达均值）
# ---------------------------------------------------------------------------
PBMC_MARKERS = {
    "CD8+ T": ["CD3D", "CD3E", "CD8A", "CD8B"],
    "CD4+ T": ["CD3D", "CD3E", "CD4", "IL7R"],
    "Naive T": ["CCR7", "LEF1", "IL7R", "SELL"],
    "B cell": ["MS4A1", "CD79A", "CD19", "CD79B"],
    "NK": ["GNLY", "NKG7", "KLRF1", "FCGR3A"],
    "Monocyte": ["LYZ", "S100A9", "S100A8", "FCN1", "CD14"],
    "Dendritic": ["CST3", "FCER1A", "CLEC10A"],
    "Platelet": ["PPBP", "PF4", "GNG11"],
}


def annotate(adata):
    clusters = adata.obs["leiden"].cat.categories
    scores = pd.DataFrame(0.0, index=clusters, columns=list(PBMC_MARKERS))
    for ct, gs in PBMC_MARKERS.items():
        present = [g for g in gs if g in adata.raw.var_names]
        if not present:
            continue
        sub = np.asarray(adata.raw[:, present].X.todense() if hasattr(adata.raw[:, present].X, "todense") else adata.raw[:, present].X)
        mean_expr = sub.mean(axis=1).ravel()
        for cl in clusters:
            mask = (adata.obs["leiden"] == cl).values
            scores.loc[cl, ct] = mean_expr[mask].mean()
    ann = scores.idxmax(axis=1).to_dict()
    # 兜底：若数据不含任何已知 marker（如无真实基因名），退化为簇编号，避免误标
    if float(scores.to_numpy().sum()) == 0:
        ann = {cl: f"Cluster {cl}" for cl in clusters}
    adata.obs["cell_type"] = adata.obs["leiden"].map(ann).astype("category")
    return ann, scores


# ---------------------------------------------------------------------------
# 7. 可视化与导出
# ---------------------------------------------------------------------------
def export(adata, marker_df, ann, scores):
    # h5ad
    adata.write_h5ad(os.path.join(OUT, "adata_processed.h5ad"))

    # UMAP 图（leiden + 注释）
    sc.pl.umap(adata, color=["leiden", "cell_type"], ncols=2,
               title=["Leiden clusters", "Auto-annotation"], save="_umap.png")

    # 聚类统计
    stats = (
        adata.obs.groupby(["leiden", "cell_type"], observed=True)
        .size().rename("n_cells").reset_index()
        .sort_values("leiden")
    )
    stats.to_csv(os.path.join(OUT, "cluster_stats.csv"), index=False)

    # marker 表
    marker_df.to_csv(os.path.join(OUT, "marker_genes.csv"), index=False)

    # 分数表
    scores.round(3).to_csv(os.path.join(OUT, "annotation_scores.csv"))

    # HTML 报告
    _html_report(adata, stats, marker_df, ann)
    return stats


def _b64(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def _html_report(adata, stats, marker_df, ann):
    umap_png = os.path.join(FIG, "umap.png")
    img = _b64(umap_png) if os.path.exists(umap_png) else ""
    ann_rows = "".join(
        f"<tr><td>{k}</td><td>{v}</td><td>{int(stats.loc[stats['leiden']==k,'n_cells'].iloc[0])}</td></tr>"
        for k, v in sorted(ann.items())
    )
    top_markers = marker_df.head(40).to_html(index=False, border=0)
    html = f"""<!doctype html><html lang="zh"><head><meta charset="utf-8">
<title>单细胞测序全流程分析报告</title>
<style>body{{font-family:-apple-system,Segoe UI,Roboto,'Microsoft YaHei',sans-serif;margin:40px;color:#1a2233;}}
h1{{color:#0b3d91;}} h2{{border-left:4px solid #0b3d91;padding-left:10px;margin-top:32px;}}
table{{border-collapse:collapse;width:100%;margin:12px 0;font-size:13px;}}
th,td{{border:1px solid #dde3ee;padding:6px 10px;text-align:left;}}
th{{background:#eef2fb;}} .meta{{background:#f5f7fc;padding:12px 16px;border-radius:8px;}}
img{{max-width:760px;border:1px solid #dde3ee;border-radius:8px;}}</style></head><body>
<h1>单细胞 RNA-seq 全流程分析报告</h1>
<div class="meta">
<p><b>生成时间</b>：{datetime.now():%Y-%m-%d %H:%M:%S}</p>
<p><b>数据来源</b>：{DATA_MODE}</p>
<p><b>分析维度</b>：{adata.n_obs} cells × {adata.n_vars} genes（过滤后）</p>
<p><b>聚类数</b>：{adata.obs['leiden'].nunique()} 个 Leiden 簇</p>
</div>
<h2>1. 流程链路</h2>
<p>原始计数矩阵 → QC（线粒体&lt;阈值 / 基因数过滤 / 低表达基因移除）→ normalize_total(1e4) → log1p
→ highly_variable_genes → scale(±10) → PCA(50) → neighbors(n_pcs=30) → leiden(res=0.6) → UMAP → rank_genes_groups(wilcoxon) → 自动注释</p>
<h2>2. UMAP 可视化</h2>
<img src="data:image/png;base64,{img}" alt="UMAP"/>
<h2>3. 聚类 → 自动注释映射</h2>
<table><tr><th>Leiden 簇</th><th>推断细胞类型</th><th>细胞数</th></tr>{ann_rows}</table>
<h2>4. Top Marker 基因（每簇前 5）</h2>
{top_markers}
<h2>5. 复现方式</h2>
<p><code>python pipeline.py</code> · 依赖见 requirements.txt · 数据自动缓存于 scanpy 默认数据集目录</p>
</body></html>"""
    with open(os.path.join(OUT, "report.html"), "w", encoding="utf-8") as f:
        f.write(html)


# ---------------------------------------------------------------------------
def main():
    print("==> [1/7] 加载数据")
    adata = load_data()
    print(f"    数据: {DATA_MODE}  shape={adata.shape}")

    print("==> [2/7] QC 过滤")
    adata = qc(adata)
    print(f"    过滤后: {adata.shape}")

    print("==> [3/7] 归一化 / HVG / PCA")
    adata = preprocess(adata)

    print("==> [4/7] 近邻图 / leiden / UMAP")
    adata = cluster(adata, resolution=1.5)

    print("==> [5/7] marker 基因")
    marker_df = markers(adata)

    print("==> [6/7] 自动注释")
    ann, scores = annotate(adata)
    print("    映射:", ann)

    print("==> [7/7] 导出结果")
    stats = export(adata, marker_df, ann, scores)
    print(stats.to_string(index=False))
    print("\nDONE. 输出目录:", OUT)


if __name__ == "__main__":
    main()
