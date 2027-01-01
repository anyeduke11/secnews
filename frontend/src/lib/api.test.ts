/** lib/api 错误信封解析 — 真实 500 六键扁平信封的 message/trace_id/retryable/error_code 保留。 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { apiFetch, ApiError, errorTraceId, getApiErrorMeta, getApiErrorMessage } from './api';

const mockFetch = vi.fn();
vi.stubGlobal('fetch', mockFetch);

const TRACE = '0123456789abcdef0123456789abcdef';

const envelope500 = {
  code: 'INTERNAL',
  error_code: 'INTERNAL',
  retryable: true,
  message: 'Internal server error',
  trace_id: TRACE,
  version: '9.9.9',
};

async function catchApiError(p: Promise<unknown>): Promise<ApiError> {
  try {
    await p;
  } catch (e) {
    if (e instanceof ApiError) return e;
    throw e;
  }
  throw new Error('apiFetch 未抛出 ApiError');
}

describe('lib/api 错误信封', () => {
  beforeEach(() => mockFetch.mockReset());

  it('真实 500 六键信封: message 保留 + trace_id/retryable/error_code 结构化解析', async () => {
    mockFetch.mockResolvedValue({
      ok: false, status: 500, statusText: 'Internal Server Error',
      json: () => Promise.resolve(envelope500),
    });
    const err = await catchApiError(apiFetch('/api/anything'));
    expect(err.status).toBe(500);
    // message 处理不破坏: 仍是后端 message, 不是 statusText
    expect(err.message).toBe('Internal server error');
    expect(err.traceId).toBe(TRACE);
    expect(err.retryable).toBe(true);
    expect(err.errorCode).toBe('INTERNAL');
    expect(errorTraceId(err)).toBe(TRACE);
  });

  it('503 合成信封 (无 trace_id) → message 保留, 结构化字段为 null', async () => {
    mockFetch.mockResolvedValue({
      ok: false, status: 503, statusText: 'Service Unavailable',
      json: () => Promise.resolve({ code: 'UNAVAILABLE', message: 'backend unavailable' }),
    });
    const err = await catchApiError(apiFetch('/api/anything'));
    expect(err.message).toBe('backend unavailable');
    expect(err.traceId).toBeNull();
    expect(err.retryable).toBeNull();
    expect(err.errorCode).toBe('UNAVAILABLE');
  });

  it('ApiError 构造向后兼容 (2 参数 = 无结构化字段)', () => {
    const err = new ApiError(404, 'not found');
    expect(err.status).toBe(404);
    expect(err.message).toBe('not found');
    expect(err.traceId).toBeNull();
    expect(err.retryable).toBeNull();
    expect(err.errorCode).toBeNull();
    expect(errorTraceId(err)).toBeNull();
    expect(errorTraceId(new Error('plain'))).toBeNull();
  });

  it('getApiErrorMeta 容错: 非对象/字段类型不符 → null, 不伪造', () => {
    expect(getApiErrorMeta(null)).toEqual({ traceId: null, retryable: null, errorCode: null });
    expect(getApiErrorMeta('oops')).toEqual({ traceId: null, retryable: null, errorCode: null });
    expect(getApiErrorMeta({ trace_id: 123, retryable: 'yes', error_code: 5 })).toEqual({
      traceId: null, retryable: null, errorCode: null,
    });
    // error_code 缺失时回退 code
    expect(getApiErrorMeta({ code: 'INVALID_PARAM' }).errorCode).toBe('INVALID_PARAM');
  });

  it('getApiErrorMessage 仍优先扁平 message (既有行为不回归)', () => {
    expect(getApiErrorMessage({ message: 'm', detail: 'd' })).toBe('m');
    expect(getApiErrorMessage({ detail: { message: 'nested' } })).toBe('nested');
    expect(getApiErrorMessage({ error: 'e' })).toBe('e');
  });
});
