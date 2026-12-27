"""advice_qa_service — v0.11.0 FR-12 advice 角色质检 (首个非 intel 引擎会话生产面)。

从 ``advice_service`` 拆出 (行数守卫 R3 先例): 质检只读草稿 + 合入 body_json["qa"]
留痕, 与生成/确认链解耦。会话装配走 agent_engine 注入面 (sessions/skills),
角色卡 = backend/config/advice_skills/advisor-qa.md (skill 名 advisor-qa)。

依赖方向: advice_qa_service → advice_service (get_draft 复用 CAS 前的读路径),
不反向; 事件文本收集 / JSON 提取与 intel_service 同法 (各自本地实现, 不跨模块
import 私有函数 —— 项目先例)。
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from typing import Any

from backend.logging_config import logger
from backend.repository.advice_repo import AdviceRepository
from backend.services.advice_service import get_draft


def _collect_text(value: Any, out: list[str]) -> None:
    """从引擎事件 payload 递归收集文本候选 (与 intel_service 同法)。"""
    if isinstance(value, str):
        out.append(value)
    elif isinstance(value, dict):
        for item in value.values():
            _collect_text(item, out)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _collect_text(item, out)


def _extract_json_object(text: str) -> dict[str, Any] | None:
    """剥离 ``` 围栏后取首个平衡 ``{...}`` 并解析; 失败返回 None。"""
    raw = text.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-zA-Z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw).strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        parsed = json.loads(raw[start : end + 1])
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


# ---------------------------------------------------------------------------
# v0.11.0 FR-12 — advice 角色质检 (首个非 intel 角色的引擎会话生产面)
# ---------------------------------------------------------------------------

#: 质检 skill 名 (backend/config/advice_skills/advisor-qa.md; systemPrompt 会话级注入)
ADVICE_QA_SKILL = "advisor-qa"
_QA_VERDICTS = ("pass", "needs_fix", "reject")


def _build_qa_data_block(draft: dict[str, Any]) -> str:
    """质检用户消息: 只放草稿数据, 角色卡口径由 advisor-qa skill 随 systemPrompt 注入
    (注入去重取舍与 intel_service v26 同型)。"""
    view = {
        "id": draft["id"],
        "advice_type": draft["advice_type"],
        "profile_ref": draft["profile_ref"],
        "intel_ref": draft["intel_ref"],
        "match_score": draft["match_score"],
        "body": draft["body"],
    }
    return "\n\n".join(
        [
            "## 待质检建议草稿\n"
            + json.dumps(view, ensure_ascii=False, indent=2),
            "只输出 JSON 对象。",
        ]
    )


def _normalize_qa(raw: Any) -> dict[str, Any]:
    """质检输出消毒: verdict 越枚举钉成 needs_fix (有疑点交人工, 不静默放行);
    issues 逐条截断 ≤100 字、最多 20 条; summary ≤400 字。"""
    verdict = raw.get("verdict") if isinstance(raw, dict) else None
    issues: list[str] = []
    if isinstance(raw, dict) and isinstance(raw.get("issues"), list):
        issues = [str(x).strip()[:100] for x in raw["issues"] if str(x).strip()][:20]
    summary = raw.get("summary") if isinstance(raw, dict) else None
    summary = summary.strip()[:400] if isinstance(summary, str) and summary.strip() else None
    pinned = verdict if verdict in _QA_VERDICTS else "needs_fix"
    if pinned == "needs_fix" and verdict not in _QA_VERDICTS:
        issues.append(f"verdict 非法值 {verdict!r}, 已钉成 needs_fix 交人工")
    return {"verdict": pinned, "issues": issues, "summary": summary}


def _collect_qa_result(session: dict[str, Any]) -> dict[str, Any] | None:
    """从会话事件逆序找首个可解析 JSON 对象 (与 intel_service._parse_events 同法)。"""
    texts: list[str] = []
    for event in session.get("events") or []:
        if isinstance(event, dict):
            _collect_text(event.get("payload"), texts)
    for candidate in reversed(texts):
        parsed = _extract_json_object(candidate)
        if parsed is not None:
            return parsed
    return None


def qa_draft(
    advice_id: str,
    *,
    repo: AdviceRepository | None = None,
    client: Any | None = None,
    poll_interval: float = 2.0,
    max_polls: int = 30,
) -> dict[str, Any]:
    """FR-12: 对草稿跑一次 advice 角色质检 — 命名会话 ``advice:{id}`` (role=advice,
    skill=advisor-qa) → 引擎回合 → 结果合入 ``body_json["qa"]`` 留痕。

    失败全路径 fail-soft (引擎不可达/报错/超时/无 JSON → ``ok=False`` + error,
    不写 qa、不阻断确认链); 草稿不存在 → 404。审计可查: session-keys 索引落
    ``advice:{id}`` 行 (role=advice), 即「该草稿由哪次 advice 会话质检」。
    """
    advice_repo = repo or AdviceRepository()
    draft = get_draft(advice_id, repo=advice_repo)
    session_key = f"advice:{advice_id}"

    from backend.agent_engine.client import EngineClientError, client_from_config

    owns_client = client is None
    result: dict[str, Any] = {
        "advice_id": advice_id,
        "session_key": session_key,
        "role": "advice",
        "skill": ADVICE_QA_SKILL,
        "ok": False,
        "verdict": None,
        "issues": [],
        "summary": None,
        "error": None,
    }
    engine = client
    if engine is None:
        try:
            engine = client_from_config()
            owns_client = True
        except Exception as e:  # 配置缺失/gate 关闭 → fail-soft, 不炸调用面
            logger.warning("advice QA 引擎客户端创建失败 (%s): %s", session_key, e)
            result["error"] = "engine_unavailable"
            return result
    try:
        created = engine.use_session(session_key, "advice", skill=ADVICE_QA_SKILL, tools=[])
        session_id = str(created.get("session_id") or "")
        result["mode"] = created.get("mode")
        engine.send_prompt(session_id, _build_qa_data_block(draft))
        for _ in range(max_polls):
            time.sleep(poll_interval)
            session = engine.get_session(session_id)
            status = session.get("status")
            if status == "error":
                result["error"] = "engine_error"
                return result
            if status != "running":
                raw = _collect_qa_result(session)
                if raw is None:
                    result["error"] = "no_json"
                    return result
                qa = _normalize_qa(raw)
                advice_repo.write_qa(
                    advice_id,
                    {
                        **qa,
                        # 持久化形状补 ok/error 两个判定键（verdict/issues/summary
                        # 与即时响应一致；checked_at 仅持久化侧、mode 仅即时响应侧，
                        # 前端均为可选）：刷新后读 body.qa 按 ok!==false 判定
                        # （复核 A34 回改 — 初版漏 ok/error，刷新后被误判为「AI 质检不可用」）。
                        "ok": True,
                        "error": None,
                        "checked_at": datetime.now(timezone.utc).isoformat(),
                        "session_key": session_key,
                        "skill": ADVICE_QA_SKILL,
                        "role": "advice",
                    },
                )
                result.update(ok=True, **qa)
                return result
        result["error"] = "timeout"
        return result
    except EngineClientError as e:
        logger.warning("advice QA 引擎不可达 (%s): %s", session_key, e)
        result["error"] = "engine_unavailable"
        return result
    except Exception as e:  # 契约漂移/形状异常按引擎不可用降级 (fail-soft 主链不炸)
        logger.warning("advice QA 异常 (%s): %s", session_key, e)
        result["error"] = "engine_error"
        return result
    finally:
        if owns_client:
            try:
                engine.close()
            except Exception:  # noqa: S110  # finally 中 close 失败不影响质检结果返回
                pass
