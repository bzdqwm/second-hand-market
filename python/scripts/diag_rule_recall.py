"""召回质量诊断：python scripts/diag_rule_recall.py

只输出**数字和 rule_id**，绝不打印规则正文/examples —— 规则库内容不落终端。

做三件事：
1. 从 rules.jsonl 的 examples 造评测查询（原样 + 扰动两种），算两路各自和融合后的
   Recall@1 / Recall@3；
2. 统计向量路 top1 相似度分布，用来定 VEC_MIN_SIM 该取多少；
3. 阈值扫描：不同 min_sim 下 Recall@3 与平均召回条数的权衡。

注意：例子里查询就来自该条规则的 examples，所以「原样」模式的分数是**上限**，
不代表线上效果；「扰动」模式（只留首尾片段、中间信息丢失）才接近真实用户写法。
"""

import asyncio
import json
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core import db, embedding                     # noqa: E402
from app.core.event_loop import run_async              # noqa: E402
from app.dao import rule_dao                           # noqa: E402
from app.services.rule import KW_WEIGHT, RRF_K, VEC_WEIGHT, tokenize   # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES_FILE = os.path.join(BASE, "app", "data", "rules.jsonl")
MAX_EXAMPLES_PER_RULE = 2      # 每条规则最多取几条 example 当查询
TOP_N = 10                     # 每路取多少条来算名次

SPLIT_RE = re.compile(r"[，,。；;！!？?、\s]+")


def build_queries():
    """返回 (原样查询, 扰动查询, rule_id → (大类, 大类名, 标题))。

    关键：先把「模板句」剔掉。语料生成器里，部分规则的 examples[1] 是同一句
    硬编码描述（每条规则都拼了同一句），拿它当查询，94 条规则全并列，
    测出来的分数没有意义。这里按「同一句话出现在 >=5 条规则里」自动识别模板句。
    """
    rows = [json.loads(l) for l in open(RULES_FILE, encoding="utf-8") if l.strip()]

    from collections import Counter
    counter = Counter(ex.strip() for r in rows for ex in (r.get("examples") or []))
    templates = {ex for ex, c in counter.items() if c >= 5}

    exact, perturbed, meta = [], [], {}
    for r in rows:
        meta[r["rule_id"]] = (r["category"], r.get("category_name") or r["category"], r["title"])
        n_used = 0
        for ex in r.get("examples") or []:
            ex = (ex or "").strip()
            if len(ex) < 4 or ex in templates:
                continue
            exact.append((r["rule_id"], ex))
            n_used += 1

            parts = [p for p in SPLIT_RE.split(ex) if p]
            if len(parts) >= 2:
                q = parts[0] + parts[-1]          # 只留首尾，中间信息丢掉
            else:
                q = ex[:max(4, int(len(ex) * 0.6))]
            perturbed.append((r["rule_id"], q))
            if n_used >= MAX_EXAMPLES_PER_RULE:
                break
    return exact, perturbed, meta


async def build_cache(queries: list[tuple[str, str]]) -> list[tuple[str, list, list]]:
    """批量编码一次，再一次 SQL 取两路 top_n。返回 [(expect, vec_rows, kw_rows)]。

    直接调 DAO 的生产函数，保证评测的就是线上那条 SQL。
    """
    texts = [t for _, t in queries]
    vectors = await embedding.encode(texts)

    cache = []
    for (expect, text), vec in zip(queries, vectors):
        # 向量路不设下限（min_sim=0），阈值的影响放在 sweep 里单独扫
        # DAO 返回 (rule_id, distance, similarity)，这里统一成 (rule_id, similarity)
        vec_rows = [(r[0], float(r[2])) for r in await rule_dao.search_vector(vec, TOP_N, 0.0)]
        kw_rows = await rule_dao.search_keyword(tokenize(text), TOP_N)
        cache.append((expect, vec_rows, [r[0] for r in kw_rows]))
    return cache


def _fuse(vec: list[tuple[str, float]], kw: list[str], min_sim: float) -> list[str]:
    """加权 RRF 融合（和生产代码同一套权重），返回按分数排序的 rule_id 列表。"""
    ranks: dict[str, dict[str, int]] = {}
    for i, (rid, sim) in enumerate(vec):
        if sim < min_sim:
            continue
        ranks.setdefault(rid, {})["vec"] = i + 1
    for i, rid in enumerate(kw):
        ranks.setdefault(rid, {})["kw"] = i + 1

    def score(rs: dict[str, int]) -> float:
        s = 0.0
        if "kw" in rs:
            s += KW_WEIGHT / (RRF_K + rs["kw"])
        if "vec" in rs:
            s += VEC_WEIGHT / (RRF_K + rs["vec"])
        return s

    return [rid for rid, _ in sorted(
        ((rid, score(rs)) for rid, rs in ranks.items()), key=lambda x: x[1], reverse=True,
    )]


def _recall_at(ranks: list) -> float:
    return sum(1 for r in ranks if r is not None) / max(1, len(ranks))


def report(name: str, cache: list[tuple[str, list, list]], meta: dict) -> None:
    vec_r1, vec_r3, kw_r1, kw_r3, fused_r3 = [], [], [], [], []
    cat_r3 = []          # 融合 top3 里有没有「同大类」的规则（近义规则互抢第一，业务上不算错）
    top1_sims, missed = [], []

    for expect, vec, kw in cache:
        v = next((i + 1 for i, (rid, _) in enumerate(vec) if rid == expect), None)
        k = next((i + 1 for i, rid in enumerate(kw) if rid == expect), None)
        fused = _fuse(vec, kw, 0.0)
        f = next((i + 1 for i, rid in enumerate(fused) if rid == expect), None)

        vec_r1.append(1 if v == 1 else None)
        vec_r3.append(1 if v is not None and v <= 3 else None)
        kw_r1.append(1 if k == 1 else None)
        kw_r3.append(1 if k is not None and k <= 3 else None)
        fused_r3.append(1 if f is not None and f <= 3 else None)

        expect_cat = meta[expect][0]
        cat_r3.append(1 if any(meta.get(rid, ("", "", ""))[0] == expect_cat for rid in fused[:3]) else None)
        if f is None or f > 3:
            missed.append((expect, fused[:3]))
        if vec:
            top1_sims.append(vec[0][1])

    print(f"\n[{name}] n={len(cache)}")
    print(f"  向量路   Recall@1={_recall_at(vec_r1):.3f}  Recall@3={_recall_at(vec_r3):.3f}")
    print(f"  关键词路 Recall@1={_recall_at(kw_r1):.3f}  Recall@3={_recall_at(kw_r3):.3f}")
    print(f"  融合后   Recall@3={_recall_at(fused_r3):.3f}   同大类命中@3={_recall_at(cat_r3):.3f}")
    if top1_sims:
        q = statistics.quantiles(top1_sims, n=10)
        print(f"  向量 top1 相似度：p10={q[0]:.3f} p50={statistics.median(top1_sims):.3f} "
              f"p90={q[8]:.3f} min={min(top1_sims):.3f} max={max(top1_sims):.3f}")

    if missed:
        print(f"  未命中 {len(missed)} 条（期望 → 实际 top3，只看 id/标题）：")
        for expect, got in missed[:12]:
            exp_t = meta[expect][2][:16]
            got_t = " | ".join(meta.get(g, ("", "", g))[2][:12] for g in got)
            print(f"    {expect} {exp_t:18s} → {got_t}")


def sweep(cache: list[tuple[str, list, list]]) -> None:
    print("\n阈值扫描：min_sim → 融合 Recall@3 / 平均返回条数")
    for ms in (0.00, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60):
        hit, total = 0, 0
        for expect, vec, kw in cache:
            fused = _fuse(vec, kw, ms)[:3]
            total += len(fused)
            hit += 1 if expect in fused else 0
        print(f"  min_sim={ms:.2f} → Recall@3={hit / len(cache):.3f}  "
              f"平均返回 {total / len(cache):.2f} 条")


async def main() -> None:
    await db.open_pool()
    try:
        await asyncio.to_thread(embedding.load_model)
        exact, perturbed, meta = build_queries()
        print(f"查询集：原样 {len(exact)} 条 / 扰动 {len(perturbed)} 条"
              f"（每条规则最多取 {MAX_EXAMPLES_PER_RULE} 个 example）")

        c_exact = await build_cache(exact)
        report("原样（上限参考）", c_exact, meta)

        c_pert = await build_cache(perturbed)
        report("扰动（接近真实）", c_pert, meta)

        sweep(c_pert)
    finally:
        await db.close_pool()


if __name__ == "__main__":
    run_async(main())