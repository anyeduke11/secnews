"""v0.8.10 P4 组织画像 API — /settings 维护入口。

路由清单:
  GET    /api/org-profiles          列表 (status 可选筛选)
  POST   /api/org-profiles          新建 (201)
  GET    /api/org-profiles/{id}     详情
  PATCH  /api/org-profiles/{id}     局部更新
  DELETE /api/org-profiles/{id}     删除

**无条件注册** (与 intel_api / v1_knowledge_intake_api 一致): 画像为人工
CRUD, 不依赖 agent_engine gate。
"""
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Body, Query

from backend.services import org_profile_service
from backend.version import APP_VERSION as API_VERSION

router = APIRouter(prefix="/api/org-profiles", tags=["org-profile"])


@router.get("", response_model=None)
async def list_profiles(
    status: str | None = Query(None, max_length=20),
) -> dict[str, Any]:
    result = await asyncio.to_thread(org_profile_service.list_profiles, status=status)
    return {"version": API_VERSION, **result}


@router.post("", status_code=201, response_model=None)
async def create_profile(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    profile = await asyncio.to_thread(
        org_profile_service.create_profile,
        name=body.get("name"),
        industry=body.get("industry"),
        tech_stack=body.get("tech_stack"),
        compliance_obligations=body.get("compliance_obligations"),
        environment=body.get("environment"),
        tlp_preference=body.get("tlp_preference"),
    )
    return {"version": API_VERSION, "profile": profile}


@router.get("/{profile_id}", response_model=None)
async def get_profile(profile_id: str) -> dict[str, Any]:
    profile = await asyncio.to_thread(org_profile_service.get_profile, profile_id)
    return {"version": API_VERSION, "profile": profile}


@router.patch("/{profile_id}", response_model=None)
async def update_profile(
    profile_id: str, body: dict[str, Any] = Body(...)
) -> dict[str, Any]:
    profile = await asyncio.to_thread(
        org_profile_service.update_profile, profile_id, body
    )
    return {"version": API_VERSION, "profile": profile}


@router.delete("/{profile_id}", response_model=None)
async def delete_profile(profile_id: str) -> dict[str, Any]:
    result = await asyncio.to_thread(org_profile_service.delete_profile, profile_id)
    return {"version": API_VERSION, **result}