"""ai_hub/prompts/ — Prompt 构造 + LLM 响应解析 (拆分自原 prompts.py)。

原 ``backend/services/ai_hub/prompts.py`` (1019 行) 按职责拆成:

- ``_scoring.py``        — 评分/摘要/实体提取共享 helper + ``ScoreParseError`` + 成本估算
- ``deep_read.py``       — 分类型深度解读 (DeepRead) profile / 框架 / prompt
- ``cve_brief.py``       — T11 SK-02 cve-impact-brief prompt + 解析
- ``inspection.py``      — T12 SK-03 inspection-materials prompt + 解析
- ``knowledge_publish.py``— T13 SK-04 knowledge 经验发布 prompt + 解析
- ``daily_intel.py``     — T14 SK-01 daily-priority-intel prompt + 解析
- ``advisors.py``        — 关注域/内容偏好建议 + 资讯告警复核 + 拒收解释 prompt
- ``__init__.py``        — 本文件, 显式 re-export 全部公开名与下划线名, 维持向后兼容

所有函数都是纯函数/无状态, 可独立测试。
"""
from __future__ import annotations

from ._scoring import (
    COST_PER_1M_TOKENS,
    ScoreParseError,
    _build_extract_entities_prompt,
    _build_score_prompt,
    _build_summary_prompt,
    _estimate_cost,
    _make_cache_key,
    _parse_entity_list,
    _parse_score,
)
from .advisors import (
    _NEWS_ALERT_REVIEW_PROMPT,
    _REJECTION_EXPLAIN_PROMPT,
    build_content_pref_advisor_prompt,
    build_interest_advisor_prompt,
    build_news_alert_review_prompt,
    build_rejection_explain_prompt,
)
from .cve_brief import (
    CVE_IMPACT_BRIEF_SCHEMA_V1,
    build_cve_impact_brief_prompt,
    parse_cve_impact_brief_response,
)
from .daily_intel import (
    DAILY_PRIORITY_INTEL_SCHEMA_V1,
    build_daily_priority_intel_prompt,
    parse_daily_priority_intel_response,
)
from .deep_read import (
    DEEP_READ_PROFILE_VERSION,
    DEEP_READ_PROFILES,
    _EVIDENCE_RULE,
    _FRAMEWORKS,
    _GENERAL_PROFILE,
    _HEAD_SECTION,
    _TAIL_SECTIONS,
    _build_deep_read_prompt,
    _framework_menu,
    deep_read_framework_lens,
    deep_read_profile_for,
    deep_read_sections,
)
from .inspection import (
    INSPECTION_MATERIALS_SCHEMA_V1,
    build_inspection_materials_prompt,
    parse_inspection_materials_response,
)
from .knowledge_publish import (
    KNOWLEDGE_PUBLISH_SCHEMA_V1,
    build_knowledge_prompt,
    parse_knowledge_publish_response,
)

__all__ = [
    "COST_PER_1M_TOKENS",
    "CVE_IMPACT_BRIEF_SCHEMA_V1",
    "DAILY_PRIORITY_INTEL_SCHEMA_V1",
    "DEEP_READ_PROFILES",
    "DEEP_READ_PROFILE_VERSION",
    "INSPECTION_MATERIALS_SCHEMA_V1",
    "KNOWLEDGE_PUBLISH_SCHEMA_V1",
    "ScoreParseError",
    "_build_deep_read_prompt",
    "_build_extract_entities_prompt",
    "_build_score_prompt",
    "_build_summary_prompt",
    "_estimate_cost",
    "_make_cache_key",
    "_parse_entity_list",
    "_parse_score",
    "build_content_pref_advisor_prompt",
    "build_cve_impact_brief_prompt",
    "build_daily_priority_intel_prompt",
    "build_inspection_materials_prompt",
    "build_interest_advisor_prompt",
    "build_knowledge_prompt",
    "build_news_alert_review_prompt",
    "build_rejection_explain_prompt",
    "deep_read_framework_lens",
    "deep_read_profile_for",
    "deep_read_sections",
    "parse_cve_impact_brief_response",
    "parse_daily_priority_intel_response",
    "parse_inspection_materials_response",
    "parse_knowledge_publish_response",
]
