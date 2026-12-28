#!/usr/bin/env python3
"""Feature-gate 接口面消融（2026-12-28 复跑；仅改输出路径，逻辑同 2026-12-22 版）。

对 9 个扩展 gate 逐一翻转默认值，重新装配 FastAPI router，比较实际
OpenAPI operation 面：默认 vs 单 gate 翻转。回答两个问题：
1. 每个 gate 是否真的控制接口面（机制必要性/有效性）；
2. 关掉它损失哪些接口、是否有 core 接口被误伤。

输出 JSON：docs/audit/gate_ablation_2026-12-28.json
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
import sys

sys.path.insert(0, str(ROOT))

from fastapi import FastAPI  # noqa: E402

from backend.api import register_routers  # noqa: E402
from backend.extensions import (  # noqa: E402
    EXTENSION_JOBS,
    EXTENSION_ROUTERS,
    extension_names,
    reset_gates,
)


def surface(overrides: dict[str, bool] | None = None) -> set[tuple[str, str]]:
    """返回 (method, path) 全集。overrides=None 表示默认 TOML。"""
    os.environ.pop("HOTSPOT_FEATURE_GATES", None)
    if overrides:
        os.environ["HOTSPOT_FEATURE_GATES"] = json.dumps({"extensions": overrides})
    reset_gates()
    app = FastAPI()
    register_routers(app)
    spec = app.openapi()
    out = set()
    for path, item in spec["paths"].items():
        for method in item:
            if method.lower() in ("get", "post", "put", "patch", "delete"):
                out.add((method.upper(), path))
    return out


def main() -> int:
    gates = list(extension_names())
    default = surface()
    results = []
    for gate in gates:
        # 默认值：从 TOML 读；翻转该 gate
        from backend.extensions import _load_gates

        os.environ.pop("HOTSPOT_FEATURE_GATES", None)
        reset_gates()
        default_value = bool(_load_gates().get(gate, False))
        toggled = surface({gate: not default_value})
        removed = sorted(default - toggled)
        added = sorted(toggled - default)
        results.append({
            "gate": gate,
            "default": default_value,
            "ablation": not default_value,
            "default_ops": len(default),
            "toggled_ops": len(toggled),
            "delta_ops": len(toggled) - len(default),
            "removed_from_default": [f"{m} {p}" for m, p in removed],
            "added_vs_default": [f"{m} {p}" for m, p in added],
            "extension_routers": EXTENSION_ROUTERS.get(gate, []),
            "extension_jobs": EXTENSION_JOBS.get(gate, []),
        })
    out = {
        "default_ops": len(default),
        "default_gates": {r["gate"]: r["default"] for r in results},
        "gates": results,
    }
    dest = ROOT / "docs" / "audit" / "gate_ablation_2026-12-28.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in results:
        print(f"{r['gate']:16} default={str(r['default']):5} -> {str(r['ablation']):5} "
              f"ops {r['default_ops']}->{r['toggled_ops']} ({r['delta_ops']:+d}) "
              f"routers={len(r['extension_routers'])} jobs={len(r['extension_jobs'])}")
    print(f"default_ops={len(default)} out={dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
