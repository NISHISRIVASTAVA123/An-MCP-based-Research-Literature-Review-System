import { ApiError } from '../services/http';

export type DataLoadStatus =
  | 'loading'
  | 'available'
  | 'refreshing'
  | 'not_generated'
  | 'empty'
  | 'partial'
  | 'stale'
  | 'unavailable'
  | 'error';

export interface SectionDataState<T> {
  status: DataLoadStatus;
  data: T;
  error: string | null;
  lastUpdatedAt: string | null;
}

export function isAbortError(err: unknown): boolean {
  return Boolean(err && typeof err === 'object' && (err as { name?: string }).name === 'AbortError');
}

export function isNotFoundError(err: unknown): boolean {
  return err instanceof ApiError && err.status === 404;
}

export function toErrorMessage(err: unknown, fallback = 'Unable to load workspace data.'): string {
  if (err instanceof Error && err.message) return err.message;
  return fallback;
}
