/**
 * v0.8.10 P4 组织画像 API 客户端 — 对齐 backend/api/org_profile_api.py。
 *
 * 路径前缀 /api/org-profiles; 列表返回 {version, items, total},
 * 变更返回 {version, profile} / {version, deleted, id}。
 * 复用 lib/api 统一封装, 错误透传后端 message。
 */

import { apiFetch, getJSON, postJSON } from '../lib/api';

export type OrgProfileStatus = 'active' | 'archived';

export interface OrgProfile {
  id: string;
  name: string;
  industry: string | null;
  tech_stack: string[];
  compliance_obligations: string[];
  environment: string | null;
  tlp_preference: string | null;
  status: OrgProfileStatus;
  created_at: string;
  updated_at: string;
}

export interface OrgProfileListResponse {
  version: string;
  items: OrgProfile[];
  total: number;
}

export interface OrgProfileResponse {
  version: string;
  profile: OrgProfile;
}

/** 可创建/更新的字段 (id/时间戳由后端生成) */
export interface OrgProfileInput {
  name?: string;
  industry?: string;
  tech_stack?: string[];
  compliance_obligations?: string[];
  environment?: string;
  tlp_preference?: string;
  status?: OrgProfileStatus;
}

function buildQuery(params: Record<string, string | number | undefined>): string {
  const qs = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') qs.set(key, String(value));
  }
  const text = qs.toString();
  return text ? `?${text}` : '';
}

export function listProfiles(status?: OrgProfileStatus): Promise<OrgProfileListResponse> {
  return getJSON<OrgProfileListResponse>(`/api/org-profiles${buildQuery({ status })}`);
}

export function createProfile(input: OrgProfileInput): Promise<OrgProfileResponse> {
  return postJSON<OrgProfileResponse>('/api/org-profiles', input);
}

export function getProfile(id: string): Promise<OrgProfileResponse> {
  return getJSON<OrgProfileResponse>(`/api/org-profiles/${encodeURIComponent(id)}`);
}

export function updateProfile(
  id: string,
  input: OrgProfileInput,
): Promise<OrgProfileResponse> {
  return apiFetch<OrgProfileResponse>(`/api/org-profiles/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    body: JSON.stringify(input),
  });
}

export function deleteProfile(id: string): Promise<{ version: string; deleted: boolean; id: string }> {
  return apiFetch(`/api/org-profiles/${encodeURIComponent(id)}`, { method: 'DELETE' });
}