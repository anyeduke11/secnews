/**
 * 许可 API 客户端 — v0.11.0 FR-16 (D11=a 离线 Ed25519 激活)
 *
 * GET  /api/license           三态 + 试用倒计时 + 机器指纹
 * POST /api/license/activate  激活码 (base64 payload.sig blob)
 */

import { getJSON, postJSON } from '../lib/api';

export type LicenseState = 'trial' | 'active' | 'expired';

export interface LicenseStatus {
  version: string;
  state: LicenseState;
  reason: string | null;
  trial_days_left: number;
  trial_started_at?: string;
  machine_id?: string;
  activated: boolean;
  enforced: boolean;
}

export function fetchLicenseStatus(): Promise<LicenseStatus> {
  return getJSON<LicenseStatus>('/api/license');
}

export function activateLicense(license: string): Promise<LicenseStatus> {
  return postJSON<LicenseStatus>('/api/license/activate', { license });
}

/** expired 402 的统一错误码 (gate 中间件契约, 前端全局提示用)。 */
export const LICENSE_EXPIRED_CODE = 'license_expired';
