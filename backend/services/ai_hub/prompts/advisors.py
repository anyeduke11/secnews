"""ai_hub/prompts/advisors.py — 关注域/内容偏好建议 + 资讯告警复核 + 拒收解释 prompt。

纯函数/无状态。
"""
from __future__ import annotations

from typing import Any


def build_interest_advisor_prompt(
    *,
    ingest_7d: list[dict[str, Any]],
    behavior_30d: list[dict[str, Any]],
    current_selected: list[str],
    domain_labels: dict[str, str],
) -> str:
    """构造关注域 AI 推荐 prompt (density T3, 设计稿 §4.2).

    输入全部为聚合统计 (域计数/占比/行为分), 无原始 URL 与标题 —
    advisor 分析的是分布, 不是具体条目。严格域枚举约束写入 prompt,
    解析侧 (interest_domain_advisor) 仍做枚举校验双保险。

    域枚举经 ``domain_labels`` 由调用方注入 (advisor 传
    ``auto_classifier.PRACTICE_DOMAIN_LABELS``) — 本模块不 import
    业务模块: auto_classifier 惰性 import ai_hub.gateway, prompts
    若反向 import 它即成 R4 守卫拦截的 services 域惰性环。
    """
    enum_lines = "\n".join(f"- {d}: {label}" for d, label in domain_labels.items())
    ingest_lines = "\n".join(
        f"- {e['domain']}: {e['count']} 条 (占比 {e['share']:.0%})"
        for e in ingest_7d
    ) or "(近 7 天无命中条目)"
    behavior_lines = "\n".join(
        f"- {e['domain']}: 行为分 {e['score']}, 近 30 天事件 {e['events_30d']} 次"
        for e in behavior_30d
    ) or "(近 30 天无行为信号)"
    selected_block = ", ".join(current_selected) or "(未勾选)"
    return (
        "你是一名安全从业者的关注域顾问。根据以下聚合统计, 推荐最多 5 个值得"
        "关注的实践域 (可为已勾选域之外的新方向, 也可建议保留现有勾选)。\n\n"
        "## 合法域枚举 (recommended 只能取以下键, 之外的任何值都会被丢弃)\n\n"
        f"{enum_lines}\n\n"
        f"## 近 7 天各域入库分布\n\n{ingest_lines}\n\n"
        f"## 近 30 天各域行为聚合 (interest_signals)\n\n{behavior_lines}\n\n"
        f"## 当前勾选域\n\n{selected_block}\n\n"
        "## 输出要求 (严格 JSON, 不允许 prose 包裹)\n\n"
        '```json\n{"recommended": ["<合法域键, ≤5 个>"], '
        '"reasons": {"<合法域键>": "<一句话理由>"}}\n```\n\n'
        "## 纪律\n"
        "1. recommended 最多 5 个, 每个都必须在合法域枚举内\n"
        "2. reasons 只为 recommended 中的域各给一句话理由 (≤60 字)\n"
        "3. 依据入库占比与行为分偏离勾选的方向给出, 不编造枚举外的域\n"
    )


def build_content_pref_advisor_prompt(
    *,
    category_behavior: list[dict[str, Any]],
    source_behavior: list[dict[str, Any]],
    current_effective: dict[str, Any],
    category_labels: dict[str, str],
) -> str:
    """内容偏好 AI 优化建议 prompt (DEV-0316) — 输入全为聚合统计, 无原始 URL/标题。

    让模型据"各类目/来源行为净分 (正=偏好/负=反感)"给出对类目/来源的三级
    建议 (more/less)。枚举由调用方注入 (category_labels), 解析侧再做枚举校验。
    """
    cat_lines = "\n".join(
        f"- {e['category']} ({category_labels.get(e['category'], e['category'])}): "
        f"净分 {e['net']} (近 30 天 {e['events']} 次交互)"
        for e in category_behavior
    ) or "(近 30 天无类目行为信号)"
    src_lines = "\n".join(
        f"- {e['source']}: 净分 {e['net']} (近 30 天 {e['events']} 次交互)"
        for e in source_behavior
    ) or "(近 30 天无来源行为信号)"
    eff = current_effective or {}
    eff_block = (
        f"类目: {eff.get('categories') or {}} · 来源: {eff.get('sources') or {}}"
    )
    return (
        "你是安全资讯工作流的推荐调优顾问。基于以下聚合统计, 对**内容类目**与"
        "**信息源**给出排序偏好建议: 读者明显偏好/反感的, 建议 more/less; 无强信号的不提。\n\n"
        "## 合法类目枚举 (categories 只能取以下键)\n\n"
        + "\n".join(f"- {k}: {v}" for k, v in category_labels.items())
        + "\n\n## 近 7 天各类目入库分布\n\n"
        + cat_lines
        + "\n\n## 近 30 天各来源行为净分 (正=偏好信号, 负=反感信号)\n\n"
        + src_lines
        + "\n\n## 当前生效偏好 (自动+手动合并)\n\n"
        + eff_block
        + "\n\n## 输出要求 (严格 JSON, 不包 prose)\n\n"
        '```json\n{"categories": {"<合法类目键>": "more|less"}, '
        '"sources": {"<来源名>": "more|less"}, '
        '"reasons": {"<键>": "<一句话理由>"}}\n```\n\n'
        "## 纪律\n"
        "1. categories 键必须在合法类目枚举内; sources 键用给定的来源名原文\n"
        "2. 每轴最多 5 项, 只提强信号 (净分明显偏正/偏负或占比异常), 弱信号不提\n"
        "3. reasons 为每个建议键各一句话 (≤60 字); 不编造枚举外的键\n"
    )


# ── 资讯告警复核 (2026-09-27 四模式 P1, gate 无关 — 常开) ──────────
_NEWS_ALERT_REVIEW_PROMPT = """你是安全资讯告警复核员。以下候选资讯已通过关键词初筛,
请逐条判断:读者(安全从业者/AI 从业者)是否需要**执行某个动作**(打补丁/排查资产/
修改配置/关注后续/参加响应), 而非纯知情。

候选列表 (JSON):
{candidates}

判定标准:
- execute=true: 有明确动作需求 — 如在野利用漏洞需排查版本、供应链投毒需查依赖、
  监管通报有报送时限
- execute=false: 纯知情/观点/行业动态, 无读者动作

只输出 JSON 数组, 不要输出其他文字:
[{{"id": "候选id", "execute": true 或 false, "reason": "一句话理由"}}"""


def build_news_alert_review_prompt(candidates: list[dict]) -> str:
    import json as _json
    slim = [
        {"id": c["id"], "rule": c["rule"], "title": c["title"][:100],
         "summary": (c.get("summary") or "")[:200]}
        for c in candidates
    ]
    return _NEWS_ALERT_REVIEW_PROMPT.format(candidates=_json.dumps(slim, ensure_ascii=False))


# ── 拒收日志解释 (2026-10-01 rejection-explain, 常开无 gate) ─────────
_REJECTION_EXPLAIN_PROMPT = """你是资讯质量门禁的解释员。以下条目被采集质量门禁拒收,
请根据标题与拒收 flag, 为每条生成一句面向普通用户的中文解释 (≤60字),
说清它为什么被拒 — 语气客观, 不评判读者, 不堆术语。

拒收条目 (JSON):
{items}

flag 参考含义: content_hash_duplicate=内容重复 / category_mismatch=分类不匹配 /
title_summary_inconsistent=标题摘要不一致 / empty_summary=摘要为空 /
author_unknown=作者无法验证 / title_spam_words=标题营销词 / noise_title=噪音标题

只输出 JSON 数组, 不要输出其他文字:
[{{"id": 条目id, "explain": "一句中文解释"}}]"""


def build_rejection_explain_prompt(items: list[dict]) -> str:
    import json as _json

    slim = [
        {"id": it["id"], "title": (it.get("title") or "")[:100],
         "flags": (it.get("reason") or "")[:120]}
        for it in items
    ]
    return _REJECTION_EXPLAIN_PROMPT.format(
        items=_json.dumps(slim, ensure_ascii=False)
    )
