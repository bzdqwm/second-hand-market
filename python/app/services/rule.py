"""规则库：灌库（离线）+ 双路召回检索（在线）。

分层和类目那边一致：
    schemas/rule.py  数据形状
    dao/rule_dao.py  只管 SQL
    services/rule.py 这一层：读语料 / 算向量 / 分词 / RRF 融合

双路召回为什么必须有：
    纯向量路对「具体词」不敏感（谐音、拆字、型号全都不认），
    纯关键词路对「换个说法」不敏感。
    两路各取 Top-N，用 RRF 按名次融合，比任何一路单独都稳。
"""

import json
import logging
import os
import time

from app.core.config import DATA_DIR
from app.core.embedding import encode
from app.dao import rule_dao
from app.schemas.rule import RuleDoc, RuleHit, RuleSearchResult
from app.services import retrieval

log = logging.getLogger("market.rule")

# ---- 检索参数（都是拿 94 条语料 + 185 条自测集调出来的，见 scripts/diag_rule_recall.py）----
VEC_MIN_SIM = 0.45   # 向量相似度下限。bge-m3 中文短文本相似度普遍 0.6 左右，
                     # 原来设 0.30 等于不设限，噪声全进来了；
                     # 但设到 0.50 会把真实命中一起砍掉（实测验收用例 top1 是 0.491）
RRF_K = 60           # RRF 公式里的平滑常数，业界默认 60
KW_WEIGHT = 2.0      # 关键词路权重。实测 2:1 比等权好：向量路在「抽象规则」上噪声大，
VEC_WEIGHT = 1.0     # 等权会把向量路的凑数召回抬进 top3（同大类命中率 0.735 → 0.741）
FINAL_TOP_K = 3      # 融合后最终返回几条（计划书要求 top-3）

# 向量路先多召回再切：要过第二级阈值，切完还得够 per_way_k 条名次给 RRF。
# 只取 5 条的话，切完可能剩 2 条，向量路在融合里的分量就被动变轻了。
VEC_RECALL_K = 10

# 第二级相对阈值。比 price 的 0.9 松一点——
# 规则库只有 94 条且语义相近的多（好几条都在讲危险品），切太狠会误杀真命中。
# 这个值必须靠 Rule-Recall@3 实测定，不能照抄 price。
RULE_RELATIVE_RATIO = 0.92

RULES_FILE = os.path.join(DATA_DIR, "rules.jsonl")

# ---- 分词器：优先 jieba，装不上就退化成字符二元组 ----
try:
    import jieba

    jieba.setLogLevel(logging.WARNING)
    TOKENIZER = "jieba"
except ImportError:  # pragma: no cover - 只在本机缺依赖时走到
    jieba = None
    TOKENIZER = "bigram"


def _has_cjk(s: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in s)


# 成色/交易噪音词：这些词在每条规则的 examples 里都会出现，
# 拿它们做关键词召回会把「iPhone 九成新」和「气枪 九成新」判成同一条。
# 分词前直接剔除，两端（语料、查询）处理方式一致。
STOP_PHRASES = (
    "九成新", "九成", "八成新", "成新", "全新", "二手", "自用", "闲置",
    "包邮", "现货", "秒发", "无划痕", "有瑕疵", "可小刀", "国行", "港版",
    "正品", "低价", "便宜", "急出", "转让", "出一件", "回收",
)


def _strip_stop_phrases(text: str) -> str:
    for w in STOP_PHRASES:
        text = text.replace(w, " ")
    return text


def tokenize(text: str) -> str:
    """把句子切成空格分隔的词元，喂给 PG 的 to_tsvector('simple', ...)。

    PG 的 simple 配置不认识中文（整句当一个词），所以必须在这里先切好。

    三条重要的过滤规则（都踩过坑）：
    1. 先剔除成色/交易噪音词（见 STOP_PHRASES），否则「九成新」会把
       手机和管制器具串成一条召回；
    2. 丢掉纯 ASCII 的短词元（`13`、`8G`、`iP`），它们在规则文本里随便就撞上；
    3. 二元组只由汉字构成，跨数字/英文的边界（`刃6`、`m纯`）没有语义价值。
    """
    text = _strip_stop_phrases((text or "").strip())
    if not text.strip():
        return ""

    if jieba is not None:
        words = [w.strip() for w in jieba.cut(text) if w.strip()]
        words = [w for w in words
                 if (_has_cjk(w) or (w.isascii() and len(w) >= 4 and w.isalnum()))]
        # 丢掉单字中文词元：「纯」「装」这类单字几乎只制造噪声，
        # 命中一条规则不代表语义相关（实测「纯装饰」会把「氧化剂与过氧化物」捞进来）
        words = [w for w in words if len(w) > 1 or not _has_cjk(w)]
        return " ".join(words)

    chars = [c for c in text if _has_cjk(c)]
    return " ".join("".join(chars[i:i + 2]) for i in range(len(chars) - 1))


def load_docs() -> list[RuleDoc]:
    """读 rules.jsonl，用 RuleDoc 校验。

    用 RuleDoc(**item) 而不是直接吃 dict：语料是手写的，
    字段名写错（例如 ruleId）会立刻炸，不会等到灌库才发现全是 None。
    """
    docs = []
    with open(RULES_FILE, encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                docs.append(RuleDoc(**json.loads(line)))
            except Exception as e:  # noqa: BLE001 - 报出具体行号比吞掉有用
                raise ValueError(f"rules.jsonl 第 {lineno} 行不合法：{e}") from e
    return docs


async def sync_rules() -> tuple[int, int]:
    """把 rules.jsonl 全部灌进 rule + rule_vec（幂等）。

    返回 (主表写入数, 向量表写入数)。
    这是离线动作：改了语料或换了 embedding 模型才需要跑，日常请求不经过它。
    """
    docs = load_docs()
    if not docs:
        log.warning("rules.jsonl 是空的，跳过灌库")
        return 0, 0

    # ① 主表：全文原样存，不切分
    rule_rows = [
        (
            d.rule_id, d.title, d.category, d.category_name or d.category,
            d.level, d.condition, json.dumps(d.examples, ensure_ascii=False),
            d.exempt, d.action, d.source, d.rule_ver,
        )
        for d in docs
    ]
    written_rules = await rule_dao.upsert_rules(rule_rows)

    # ② 向量表：一条规则一个向量 + 一份分词文本
    #    标题单独切一份传下去（DAO 用 setweight 给 A 权重），正文用 B 权重
    texts = [d.embed_text for d in docs]
    vectors = await encode(texts)
    vec_rows = [
        (
            d.rule_id, d.title, d.embed_text, vector,
            tokenize(d.embed_text), tokenize(d.title), d.category, d.level, d.rule_ver,
        )
        for d, vector in zip(docs, vectors)
    ]
    written_vecs = await rule_dao.upsert_vecs(vec_rows)

    log.info("规则库灌入完成：rule=%s 条，rule_vec=%s 条（分词器：%s）",
             written_rules, written_vecs, TOKENIZER)
    return written_rules, written_vecs


def _rrf(ranks: dict[str, float], k: int = RRF_K) -> float:
    """加权 Reciprocal Rank Fusion：把两路的名次折算成一个分。

    为什么要名次而不是原始分数：向量相似度（0~1）和 ts_rank（无量纲）
    根本不在一个量纲上，直接相加没意义；名次是唯一可比的。

    为什么要加权：这条路和向量路的可信度不对等。抽象规则（「含有…内容」这类）
    在向量空间里彼此几乎分不开，向量路的第 1 名经常是噪声；关键词路虽然怕换说法，
    但命中就基本是真命中。所以关键词路给 2 倍权重。
    """
    total = 0.0
    if "kw" in ranks:
        total += KW_WEIGHT / (k + ranks["kw"])
    if "vec" in ranks:
        total += VEC_WEIGHT / (k + ranks["vec"])
    return total


async def search(text: str, per_way_k: int = 5) -> RuleSearchResult:
    """双路召回 + RRF 融合，返回最终 Top-3。

    步骤：
      ① 商品文本 → 向量 → 向量路 Top-N
      ② 商品文本 → 分词 → 关键词路 Top-N
      ③ 两路按 rule_id 合并，各自记录名次
      ④ RRF 打分排序，取前 3
      ⑤ 回主表取原文（含豁免）
    """
    started = time.perf_counter()
    text = (text or "").strip()
    if not text:
        return RuleSearchResult(query=text, took_ms=0)

    # ① 向量路（第一级在 SQL 里、第二级在 retrieval 里，一行搞定）
    vec_rows = await retrieval.recall(
        text, rule_dao.search_vector, top_k=VEC_RECALL_K,
        min_sim=VEC_MIN_SIM, relative_ratio=RULE_RELATIVE_RATIO,
    )
    # 只取前 per_way_k 条进 RRF：名次 6 以后贡献的分太小，还容易挤掉关键词路的真命中
    vec_rank = {row[0]: idx + 1 for idx, row in enumerate(vec_rows[:per_way_k])}

    # ② 关键词路（返回 (rule_id, cover, rank)，名次在这里重新编）
    kw_rows = await rule_dao.search_keyword(tokenize(text), per_way_k)
    kw_rank = {row[0]: idx + 1 for idx, row in enumerate(kw_rows)}
    kw_cover = {row[0]: int(row[1]) for row in kw_rows}

    # ③④ 融合排序
    merged: dict[str, dict] = {}
    for rid, rank in vec_rank.items():
        merged.setdefault(rid, {})["vec"] = rank
    for rid, rank in kw_rank.items():
        merged.setdefault(rid, {})["kw"] = rank

    scored = sorted(
        ((rid, _rrf(r)) for rid, r in merged.items()),
        key=lambda x: x[1],
        reverse=True,
    )[:FINAL_TOP_K]

    # ⑤ 取原文
    details = await rule_dao.fetch_rules([rid for rid, _ in scored])

    hits: list[RuleHit] = []
    for rid, score in scored:
        d = details.get(rid)
        if not d:
            continue
        title, category, level, condition, examples, exempt, action, source, rule_ver = d
        hits.append(RuleHit(
            rule_id=rid,
            title=title,
            category=category,
            level=level,
            condition=condition,
            examples=rule_dao.parse_examples(examples),
            exempt=exempt,
            action=action,
            source=source,
            rule_ver=rule_ver,
            score=round(score, 6),
            by="both" if (rid in vec_rank and rid in kw_rank) else ("vector" if rid in vec_rank else "keyword"),
            vec_rank=vec_rank.get(rid),
            kw_rank=kw_rank.get(rid),
            kw_cover=kw_cover.get(rid, 0),
        ))

    took = int((time.perf_counter() - started) * 1000)
    log.info("规则检索：vec=%s kw=%s 融合=%s 耗时=%sms",
             len(vec_rank), len(kw_rank), len(hits), took)
    return RuleSearchResult(
        query=text, hits=hits, took_ms=took,
        vec_hits=len(vec_rank), kw_hits=len(kw_rank),
    )