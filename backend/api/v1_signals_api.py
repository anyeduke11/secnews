"""v1.0 T15 Signal API — **已于 v0.11.0 R1 退役** (决策卡 3 前半).

`v1_signals` 自动采集桥于 V3-2 停写 (最后写入 2026-12-02), 前端自 v0.9.0
B-6 起零调用; 唯一读面 `GET /api/v1/signals` 仅剩 golden 走查脚本字面量引用。
v0.11.0 R1 剃刀批次: 端点转 410 五键信封 (见 ``backend/main._RETIRED_PREFIXES``,
replacement=`/api/hotspots`), handler 实现删除。

本模块保留为空 router (仍登记于 ``backend/core/routers.py`` / ``_registry_extensions``)
以避免 loader/注册面改动; 空 router 不产出 OpenAPI operation。底层读能力
``signal_service.list_recent_signals`` 与写路径 ``v1_evidence_service`` 仍在
(数据表 `v1_signals` / `v1_subjects` 的归档 DROP 属另批数据迁移 162, 不在本批)。
"""
from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/signals", tags=["v1-signals"])
