export type ApiErrorKind =
  | 'workflow_lock_conflict'
  | 'stale_version_conflict'
  | 'conflict'
  | 'validation'
  | 'rate_limit'
  | 'not_found'
  | 'server'
  | 'network'
  | 'unknown';

export class ApiError extends Error {
  status: number;
  kind: ApiErrorKind;
  rawDetail: unknown;
  workflowRunId?: string;

  constructor(message: string, status: number, kind: ApiErrorKind, rawDetail?: unknown, workflowRunId?: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.kind = kind;
    this.rawDetail = rawDetail;
    this.workflowRunId = workflowRunId;
  }
}

export function extractErrorMessage(detail: unknown, fallback: string): string {
  if (!detail) return fallback;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    const msgs = detail
      .map((item) => (typeof item === 'string' ? item : item?.msg ? `${(item.loc || []).slice(-1)[0] || 'field'}: ${item.msg}` : null))
      .filter(Boolean);
    return msgs.length > 0 ? msgs.join('; ') : fallback;
  }
  if (typeof detail === 'object') {
    const obj = detail as Record<string, any>;
    if (Array.isArray(obj.errors) && obj.errors.length > 0) {
      return obj.errors.join('; ');
    }
    if (typeof obj.detail === 'string') return obj.detail;
    if (typeof obj.message === 'string') return obj.message;
  }
  return fallback;
}

export function classifyHttpError(status: number, body: any, fallbackMessage: string): ApiError {
  const detail = body?.detail ?? body;
  const msg = extractErrorMessage(detail, fallbackMessage);
  const low = msg.toLowerCase();

  if (status === 409) {
    const wfMatch = msg.match(/workflow ['"]([a-zA-Z0-9-]+)['"]/i);
    if (low.includes('stale intervention conflict') || low.includes('preview token') || low.includes('expected_version_token')) {
      return new ApiError(msg, 409, 'stale_version_conflict', detail);
    }
    if (low.includes('autonomous workflow') || low.includes('active autonomous workflow') || low.includes('/interventions')) {
      return new ApiError(msg, 409, 'workflow_lock_conflict', detail, wfMatch?.[1]);
    }
    return new ApiError(msg, 409, 'conflict', detail);
  }
  if (status === 422 || status === 400) {
    return new ApiError(msg, status, 'validation', detail);
  }
  if (status === 429) {
    return new ApiError(msg, 429, 'rate_limit', detail);
  }
  if (status === 404) {
    return new ApiError(msg, 404, 'not_found', detail);
  }
  if (status >= 500) {
    return new ApiError(msg, status, 'server', detail);
  }
  return new ApiError(msg, status, 'unknown', detail);
}

export async function apiFetch<T>(
  input: string,
  init?: RequestInit & { fallbackError?: string }
): Promise<T> {
  const fallbackError = init?.fallbackError || 'Request failed';
  let res: Response;
  try {
    res = await fetch(input, init);
  } catch (err: any) {
    if (err?.name === 'AbortError') throw err;
    throw new ApiError(
      'Unable to reach the ResearchMind server. Check that the backend service is running.',
      0,
      'network',
      err?.message
    );
  }

  if (!res.ok) {
    let body: any = null;
    try {
      body = await res.json();
    } catch {
      body = { detail: await res.text().catch(() => '') };
    }
    throw classifyHttpError(res.status, body, fallbackError);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}
