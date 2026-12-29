"""builtin_fetch 端点白名单声明 (V0.8.11 R3/B1) — 引擎侧 registry 的唯一真相源。

规则:
- **只读**: 只允许 ``GET``; 任何写方法在 ``add_endpoint`` 就被拒绝 (不是装载时才过滤),
  所以 "登记一个写端点" 这条路从源头就不存在, registry 清空即封掉取数能力。
- **路径必须是静态路径**: 不接受 ``{param}`` 模板 (避免引擎侧拼路径绕过白名单),
  需要按 id 取数的端点等 B2 需要时再单独设计 (届时也必须逐条白名单)。
- **物化**: ``ensure_agent_dir`` 把 ``registry_payload()`` 写成 ``agent_dir/tools-registry.json``,
  supervisor 经 ``AGENT_ENGINE_TOOL_REGISTRY`` 告知引擎路径; 引擎装载时再次过滤非 GET (双保险)。

端点对应消费场景 (spec B1: 读资讯 / 读知识 / 读兴趣标签;
v0.11.0 FR-8 扩面: 读情报 / 案件 / run+回执 / 告警 / 建议 — 态势读取面)。
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

TOOL_NAME = "builtin_fetch"
REGISTRY_FILENAME = "tools-registry.json"


class RegistryError(ValueError):
    """白名单声明非法 (写方法 / 非静态路径 / 空 id)。"""


@dataclass(frozen=True)
class Endpoint:
    id: str
    method: str
    path: str
    description: str
    params: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "method": self.method,
            "path": self.path,
            "description": self.description,
            "params": list(self.params),
        }


_REGISTRY: dict[str, Endpoint] = {}
# 每次登记/清空 +1 —— 供 TokenAuthMiddleware 缓存取数白名单时判断是否失效
# (Item 27: 不能每请求重建白名单, 也不能在 registry 变更后继续用旧缓存)。
_REGISTRY_GENERATION = 0


def add_endpoint(
    *,
    id: str,
    path: str,
    description: str,
    method: str = "GET",
    params: tuple[str, ...] = (),
) -> Endpoint:
    """登记只读端点 (同 id 覆盖)。写方法 / 动态路径直接抛错, 不进白名单。"""
    if not id.strip():
        raise RegistryError("endpoint id 不能为空")
    if method.upper() != "GET":
        raise RegistryError(f"builtin_fetch 只允许 GET, 拒绝登记 {method!r} ({id})")
    if not path.startswith("/") or "{" in path or "}" in path:
        raise RegistryError(f"端点必须是静态绝对路径, 收到 {path!r} ({id})")
    ep = Endpoint(id=id.strip(), method="GET", path=path, description=description, params=tuple(params))
    _REGISTRY[ep.id] = ep
    _bump_generation()
    return ep


def reset() -> None:
    """清空白名单 (封工具: 引擎装载到空表 → 拒绝一切取数)。"""
    _REGISTRY.clear()
    _bump_generation()


def _bump_generation() -> None:
    global _REGISTRY_GENERATION
    _REGISTRY_GENERATION += 1


def registry_generation() -> int:
    """白名单内容版本号 (登记/清空即变); 缓存方据此失效。"""
    return _REGISTRY_GENERATION


def registry() -> tuple[Endpoint, ...]:
    return tuple(_REGISTRY[k] for k in sorted(_REGISTRY))


def endpoint_ids() -> tuple[str, ...]:
    return tuple(e.id for e in registry())


def registry_payload() -> dict[str, object]:
    return {
        "tool": TOOL_NAME,
        "endpoints": [e.to_dict() for e in registry()],
    }


def write_registry(target: Path) -> Path:
    """原子物化白名单文件 (0600, 与 models.json 同纪律); ``target`` 是**文件路径**。"""
    target = Path(target)
    parent = target.parent
    parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(parent), prefix=".tools-registry.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(registry_payload(), fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.chmod(tmp, 0o600)
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return target


def read_registry(path: Path) -> list[dict[str, object]]:
    """读回已物化的 registry (仅 GET 条目; 损坏/缺失 → 空表, fail-closed)。"""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    items = raw.get("endpoints") if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        return []
    return [i for i in items if isinstance(i, dict) and str(i.get("method", "")).upper() == "GET"]


# --- 内置只读端点 (引擎可见的全部业务取数面) --------------------------------
add_endpoint(
    id="hotspots.list",
    path="/api/hotspots",
    description="资讯列表 (可按分类/时间窗/关键词过滤)",
    params=("category", "time_range", "cursor", "limit", "keyword"),
)
add_endpoint(
    id="knowledge.items",
    path="/api/knowledge/items",
    description="知识库条目列表 (可按域过滤)",
    params=("domain", "limit"),
)
add_endpoint(
    id="interest.weights",
    path="/api/interest/weights",
    description="兴趣标签权重 (内容相关性画像)",
)
# --- v0.11.0 FR-8 态势读取面扩展 (C4: 3 → 11; PRD §5 FR-8 端点清单
#     + action.list 链闭环补登 — run.list 需 action_id, 引擎须先能查行动) --
add_endpoint(
    id="intel.items",
    path="/api/intel/items",
    description="情报列表 (研判链输入面, 可按状态/域过滤)",
    params=("status", "intel_domain", "limit", "offset"),
)
add_endpoint(
    id="intel.detail",
    path="/api/intel/detail",
    description="单条情报详情 (query 参数 id, 静态路径免模板)",
    params=("id",),
)
add_endpoint(
    id="case.list",
    path="/api/v1/cases",
    description="案件列表 (行链态势)",
    params=("status", "priority", "owner_role", "subject_id", "limit", "offset"),
)
add_endpoint(
    id="action.list",
    path="/api/v1/actions",
    description="行动列表 (需 case_id; 链闭环: case→action_id→run.list)",
    params=("case_id", "status", "judgment_id", "limit", "offset"),
)
add_endpoint(
    id="run.list",
    path="/api/v1/runs",
    description="执行 run 列表 (需 action_id 过滤)",
    params=("action_id", "status", "limit", "offset"),
)
add_endpoint(
    id="run.receipt",
    path="/api/v1/run-receipts",
    description="单 run 人工回执 (三件套账本, query 参数 run_id)",
    params=("run_id",),
)
add_endpoint(
    id="alert.list",
    path="/api/observability/alerts/active",
    description="活跃告警 (24h 窗口, critical 优先)",
)
add_endpoint(
    id="advice.drafts",
    path="/api/v1/advice",
    description="建议列表 (研判产出, 可按状态过滤)",
    params=("status", "advice_type", "profile_ref", "intel_ref", "limit", "offset"),
)


__all__ = [
    "REGISTRY_FILENAME",
    "TOOL_NAME",
    "Endpoint",
    "RegistryError",
    "add_endpoint",
    "endpoint_ids",
    "read_registry",
    "registry",
    "registry_generation",
    "registry_payload",
    "reset",
    "write_registry",
]
