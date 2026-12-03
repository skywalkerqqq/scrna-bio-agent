"""知识数据平面 · 本地知识库（无需下载任何大模型权重）。

用字符级 TF-IDF + 余弦相似做轻量检索，把领域 markdown 变成可问答资产。
对齐报告阶段1（私有知识问答，最低风险最先上）。若日后接入 BGE-M3 + Milvus，
只需替换本类的 ``search`` 实现，接口不变——对应通用 Agent 中台 capability/rag 的能力抽象。

文档默认指向 ``apps/bioinf/data/knowledge_docs``；应用可传入 ``docs_dir`` 覆盖。
"""
import glob
import os

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from agent_platform.common.config import PROJECT_ROOT

DEFAULT_DOCS_DIR = os.path.join(
    PROJECT_ROOT, "apps", "bioinf", "data", "knowledge_docs"
)


class KnowledgeBase:
    def __init__(self, docs_dir: str | None = None):
        self.docs_dir = os.path.abspath(docs_dir or DEFAULT_DOCS_DIR)
        self.docs: list[str] = []
        self.meta: list[str] = []
        paths = sorted(
            glob.glob(os.path.join(self.docs_dir, "*.md"))
            + glob.glob(os.path.join(self.docs_dir, "*.txt"))
        )
        for p in paths:
            try:
                with open(p, encoding="utf-8") as f:
                    text = f.read()
            except Exception:
                continue
            if text.strip():
                self.docs.append(text)
                self.meta.append(os.path.basename(p))
        if self.docs:
            # 字符级 n-gram 对中文无需分词即可工作
            self.vec = TfidfVectorizer(analyzer="char", ngram_range=(1, 2), min_df=1)
            self.matrix = self.vec.fit_transform(self.docs)
        else:
            self.matrix = None

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        if not self.docs:
            return []
        q = self.vec.transform([query])
        sims = cosine_similarity(q, self.matrix)[0]
        order = np.argsort(sims)[::-1][:top_k]
        out = []
        for i in order:
            if sims[i] > 0:
                out.append(
                    {
                        "doc": self.meta[i],
                        "score": round(float(sims[i]), 4),
                        "snippet": self.docs[i][:700],
                    }
                )
        return out

    def status(self) -> dict:
        return {"doc_count": len(self.docs), "docs": self.meta}
