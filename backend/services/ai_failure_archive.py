"""v0.8.12 FR-P1-03 — AI 生成最终失败样本留档 (knowledge / advice).

契约:
- 每次「重试耗尽后仍失败」追加一行 JSON 到 ``ai-failures-YYYY-MM-DD.jsonl``
  (字段白名单: ts / stage / ref / input_sha256(prompt 摘要 16 hex) /
  input_head(prompt 前 200 字符片段) / raw(前 2KB) / error(前 500 字符));
- **无自动保留/清理策略**: 只追加不轮转, 体积靠人工巡检 (workspace/ 不入库, 可整体清空);
- 默认落 ``<repo>/workspace/ai-failures/`` — workspace/ 为四域删除后的工作区根,
  整体 gitignored (与 p4/p5/p6-drill 执行产物同惯例), 按日一个文件;
- env ``HOTSPOT_AI_FAILURE_ARCHIVE_DIR`` 可重定向 (conftest 测试隔离用,
  防止测试写真实 workspace/ — 该根在生产数据哨兵名单内);
- 留档是失败后的旁路: 写失败只 warning, 绝不影响主链 fail-open/fail-soft 语义。
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.logging_config import logger

_DEFAULT_DIR = Path(__file__).resolve().parents[2] / "workspace" / "ai-failures"
_RAW_LIMIT = 2048


def archive_dir() -> Path:
    raw = os.environ.get("HOTSPOT_AI_FAILURE_ARCHIVE_DIR")
    return Path(raw) if raw else _DEFAULT_DIR


def archive_failure(
    stage: str,
    ref: str,
    prompt: str,
    raw: str | None,
    error: BaseException | str | None,
) -> None:
    """最终失败样本追加落 jsonl; 任何写入异常 fail-soft 吞掉 (只 warning)。"""
    try:
        d = archive_dir()
        d.mkdir(parents=True, exist_ok=True)
        now = datetime.now(timezone.utc)
        if isinstance(error, BaseException):
            err_text = f"{type(error).__name__}: {error}"
        else:
            err_text = str(error or "")
        record: dict[str, Any] = {
            "ts": now.isoformat(timespec="seconds"),
            "stage": stage,
            "ref": ref,
            "input_sha256": hashlib.sha256((prompt or "").encode("utf-8")).hexdigest()[:16],
            "input_head": (prompt or "")[:200],
            "raw": (raw or "")[:_RAW_LIMIT],
            "error": err_text[:500],
        }
        path = d / f"ai-failures-{now:%Y-%m-%d}.jsonl"
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception as exc:  # 主链已失败, 留档不得再抛
        logger.warning("AI 失败样本留档写入失败 stage={} ref={}: {}", stage, ref, exc)
