"""ai_hub/prompts/_scoring.py — 评分/摘要/实体提取的 prompt 构造与响应解析。

无状态共享 helper (纯函数), 由 ``prompts/__init__.py`` re-export 维持向后兼容。
"""
from __future__ import annotations

import hashlib
import json
import re

# v0.8.6 P0-6 (审计 E3): DEFAULT_SCORE(5.0) 假成功删除 — 模型拒绝/超时/
# 响应无数字一律走失败路径 (ScoreParseError / gateway 返回 None), 不缓存
# 不编造分数不记 ok=True。

# 成本估算 (USD per 1M tokens) — 近似值
COST_PER_1M_TOKENS: dict[str, float] = {
    "gpt-4o-mini": 0.15,
    "gpt-4o": 5.0,
    "qwen-turbo": 0.3,
    "qwen-plus": 0.8,
    "claude-3-5-haiku-20241022": 0.8,
    "claude-3-5-sonnet-20241022": 3.0,
    # Ollama 本地模型零成本
}


def _estimate_cost(model: str, tokens: int) -> float:
    """估算一次 LLM 调用的 USD 成本."""
    if tokens <= 0:
        return 0.0
    rate = COST_PER_1M_TOKENS.get(model, 0.5)  # 默认 $0.5/1M
    return (tokens / 1_000_000) * rate


def _make_cache_key(prefix: str, content: str) -> str:
    """生成缓存 key: {prefix}:{sha256(content)[:16]}."""
    h = hashlib.sha256(content.encode()).hexdigest()[:16]
    return f"{prefix}:{h}"


def _build_score_prompt(content: str) -> str:
    """构建评分 prompt."""
    MAX_LEN = 2000
    truncated = content[:MAX_LEN]
    return (
        "Rate the following article on a scale of 0.0 to 10.0 based on its "
        "relevance to AI and cybersecurity. Consider: technical depth, novelty, "
        "practical applicability. Return ONLY a number between 0 and 10.\n\n"
        f"Article:\n{truncated}"
    )


def _build_summary_prompt(text: str) -> str:
    """构建摘要 prompt."""
    MAX_LEN = 4000
    truncated = text[:MAX_LEN]
    return (
        "Summarize the following text in 2-3 sentences. "
        "Focus on key technical points and actionable insights.\n\n"
        f"{truncated}"
    )


class ScoreParseError(ValueError):
    """LLM 响应中解析不出评分 — v0.8.6 P0-6 (审计 E3)。

    模型拒绝回答 / 超时截断 / 返回无数字文本均属此类; 调用方必须把它
    当作**失败**处理 (换 provider 重试或显式 unknown), 不得回落默认分。
    """


def _parse_score(raw: str) -> float:
    """从 LLM 响应中解析评分; 解析失败抛 :class:`ScoreParseError`。"""
    match = re.search(r"(\d+(?:\.\d+)?)", (raw or "").strip())
    if not match:
        raise ScoreParseError(f"no numeric score in response: {raw[:120]!r}")
    val = float(match.group(1))
    return max(0.0, min(10.0, val))


def _parse_entity_list(raw: str) -> list[str]:
    """从 LLM 响应中解析实体列表."""
    # 尝试 JSON 解析
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(e) for e in parsed]
    except (json.JSONDecodeError, TypeError):
        pass
    # 尝试行解析
    entities = []
    for line in raw.strip().split("\n"):
        line = line.strip().strip("- ").strip('"').strip("'")
        if line and not line.startswith("{"):
            entities.append(line)
    return entities[:20]  # 最多 20 个实体


# 兼容: 旧 gateway.py 内部 _build_score_prompt 也拼了 extract_entities prompt (行 208-211),
# 此处作为 _build_extract_entities_prompt 单独暴露, 避免每个任务循环里都写 4 行字面量
def _build_extract_entities_prompt(content: str) -> str:
    """构建实体提取 prompt."""
    return (
        "Extract named entities (person/company/technology/product) "
        f"from the following text. Return as a JSON list of strings:\n\n{content}"
    )
