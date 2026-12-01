"""skill 注入 — 后端组装会话系统提示词 (V0.8.11 B1 四要素之 skill / 系统提示词)。

口径 (spec §2 要素②): **后端组装注入, 网关不加载文件**。引擎侧只接受 ``systemPrompt`` 字符串,
不感知 skill 文件的存在。

- skill 源: ``backend/config/{intel,advice,workflow,knowledge}_skills/*.md`` (v0.8.10 已落地的
  四类建议/知识/工作流技能文档)。
- 全程 fail-soft: 目录缺失、skill 不存在、读盘失败 → 返回 ``None``/空, 不抛、不阻断会话创建
  (对齐 F3 回退纪律: 能力缺位只是少一段提示词, 不该把任务打挂)。
- ``AE_SYSTEM_PREFIX`` env 提供全局前缀, skill 正文叠加在其后。
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

from .config import SYSTEM_PREFIX_ENV

log = logging.getLogger(__name__)

#: skill 目录 (相对 backend/config), 顺序即检索顺序
SKILL_DIRS: tuple[str, ...] = ("intel_skills", "advice_skills", "workflow_skills", "knowledge_skills")

MAX_SKILL_CHARS = 12_000


def config_root() -> Path:
    return Path(__file__).resolve().parents[1] / "config"


def list_skills(root: Path | None = None) -> dict[str, Path]:
    """name → md 路径 (同名以先出现的目录为准)。"""
    base = config_root() if root is None else root
    out: dict[str, Path] = {}
    for sub in SKILL_DIRS:
        d = base / sub
        if not d.is_dir():
            continue
        for md in sorted(d.glob("*.md")):
            out.setdefault(md.stem, md)
    return out


def resolve_skill(name: str, root: Path | None = None) -> Path | None:
    """按名定位 skill 文件; 不存在 / 越名 (路径分隔符) → None。"""
    if not name or any(sep in name for sep in ("/", "\\", "..")):
        return None
    return list_skills(root).get(name)


def load_skill(name: str, root: Path | None = None) -> str | None:
    """读 skill 正文; 缺失或读失败 → None (fail-soft, 只记 warning)。"""
    path = resolve_skill(name, root)
    if path is None:
        log.debug("skill 未命中: %s", name)
        return None
    try:
        text = path.read_text(encoding="utf-8").strip()
    except OSError as e:
        log.warning("skill 读取失败 %s: %s", path, e)
        return None
    if not text:
        return None
    return text[:MAX_SKILL_CHARS]


def system_prefix(env: dict[str, str] | None = None) -> str:

    source = os.environ if env is None else env
    return (source.get(SYSTEM_PREFIX_ENV) or "").strip()


def compose_system_prompt(
    skill: str | None = None,
    *,
    prefix: str | None = None,
    extra: str | None = None,
    root: Path | None = None,
    env: dict[str, str] | None = None,
) -> str | None:
    """AE_SYSTEM_PREFIX + skill 正文 (+ extra 补充说明) 组装成一段 systemPrompt。

    全空 → ``None`` (不注入, 由引擎只挂 role 提示)。
    """
    head = (prefix if prefix is not None else system_prefix(env)).strip()
    parts = [head] if head else []
    if skill:
        body = load_skill(skill, root)
        if body:
            parts.append(f"## 技能: {skill}\n\n{body}")
        else:
            log.warning("skill %r 不可用, 会话按无 skill 继续", skill)
    if extra and extra.strip():
        parts.append(extra.strip())
    return "\n\n".join(parts) if parts else None


__all__ = [
    "MAX_SKILL_CHARS",
    "SKILL_DIRS",
    "compose_system_prompt",
    "config_root",
    "list_skills",
    "load_skill",
    "resolve_skill",
    "system_prefix",
]
