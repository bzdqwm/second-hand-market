"""融合参数实验：python scripts/eval_fusion.py

问题：等权 RRF 融合后 Recall@3 反而低于关键词路单独的表现 ——
向量路在这批「抽象规则」上的召回是噪声，等权把噪声抬进了第一名。

这个脚本扫两组参数，只输出数字：
  1. 两路权重 (kw, vec)
  2. 向量路相似度下限 min_sim（bge-m3 中文短文本相似度普遍 0.6 左右，
     原来的 0.30 等于不设限）
"""

import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from diag_rule_recall import build_cache, build_queries    # noqa: E402
from app.core import db, embedding                                  # noqa: E402
from app.core.event_loop import run_async                           # noqa: E402
from app.services.rule import RRF_K                                 # noqa: E402


def meta_get(meta: dict, rid: str) -> tuple:
    """meta 缺条目时给个空壳，别为了查个大类把评测跑崩。"""
    return meta.get(rid, ("", "", rid))


def fuse(vec, kw, min_sim, w_kw, w_vec, top_k=3):
    ranks = {}
    for i, (rid, sim) in enumerate(vec):
        if sim < min_sim:
            continue
        ranks.setdefault(rid, {})["vec"] = i + 1
    for i, rid in enumerate(kw):
        ranks.setdefault(rid, {})["kw"] = i + 1

    def score(rs):
        s = 0.0
        if "kw" in rs:
            s += w_kw / (RRF_K + rs["kw"])
        if "vec" in rs:
            s += w_vec / (RRF_K + rs["vec"])
        return s

    return [rid for rid, _ in sorted(
        ((rid, score(rs)) for rid, rs in ranks.items()), key=lambda x: x[1], reverse=True,
    )][:top_k]


def recall(cache, meta, min_sim, w_kw, w_vec):
    exact_hit, cat_hit = 0, 0
    for expect, vec, kw in cache:
        top = fuse(vec, kw, min_sim, w_kw, w_vec)
        if expect in top:
            exact_hit += 1
        expect_cat = meta[expect][0]
        if any(meta_get(meta, rid)[0] == expect_cat for rid in top):
            cat_hit += 1
    n = max(1, len(cache))
    return exact_hit / n, cat_hit / n


async def main():
    await db.open_pool()
    try:
        await asyncio.to_thread(embedding.load_model)
        exact, perturbed, meta = build_queries()
        print(f"查询集：原样 {len(exact)} / 扰动 {len(perturbed)}")
        c_exact = await build_cache(exact)
        c_pert = await build_cache(perturbed)

        print("\n权重扫描（min_sim=0.0）：格式 = 精确Recall@3 / 同大类@3")
        print(f"{'kw:vec':>10} {'原样':>16} {'扰动':>16}")
        for w_kw, w_vec in ((1, 1), (1.5, 1), (2, 1), (3, 1), (5, 1), (1, 0)):
            e = recall(c_exact, meta, 0.0, w_kw, w_vec)
            p = recall(c_pert, meta, 0.0, w_kw, w_vec)
            print(f"{f'{w_kw:g}:{w_vec:g}':>10} {e[0]:.3f}/{e[1]:.3f}   {p[0]:.3f}/{p[1]:.3f}")

        print("\nmin_sim 扫描（权重 2:1）：格式 = 精确Recall@3 / 同大类@3")
        for ms in (0.0, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65):
            e = recall(c_exact, meta, ms, 2, 1)
            p = recall(c_pert, meta, ms, 2, 1)
            print(f"  min_sim={ms:.2f}  原样 {e[0]:.3f}/{e[1]:.3f}   扰动 {p[0]:.3f}/{p[1]:.3f}")

        print("\n纯关键词路（权重 1:0）作对照：")
        e = recall(c_exact, meta, 0.0, 1, 0)
        p = recall(c_pert, meta, 0.0, 1, 0)
        print(f"  原样 {e[0]:.3f}/{e[1]:.3f}   扰动 {p[0]:.3f}/{p[1]:.3f}")
    finally:
        await db.close_pool()


if __name__ == "__main__":
    run_async(main())