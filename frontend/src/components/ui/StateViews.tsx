import React from 'react';
import { AlertTriangle, Inbox, RefreshCw } from 'lucide-react';
import { Button } from './Button';

export const EmptyState: React.FC<{
  icon?: React.ReactNode;
  title: string;
  description?: React.ReactNode;
  action?: React.ReactNode;
}> = ({ icon, title, description, action }) => (
  <div
    className="rm-card"
    style={{
      padding: 'var(--space-10) var(--space-6)',
      textAlign: 'center',
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'center',
      gap: 'var(--space-3)',
    }}
  >
    <div
      style={{
        width: 44,
        height: 44,
        borderRadius: 'var(--radius-full)',
        background: 'var(--color-surface-muted)',
        color: 'var(--color-text-muted)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      {icon || <Inbox size={20} aria-hidden="true" />}
    </div>
    <h3 style={{ fontSize: 'var(--text-base)', fontWeight: 700 }}>{title}</h3>
    {description && (
      <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)', maxWidth: 460 }}>
        {description}
      </p>
    )}
    {action && <div style={{ marginTop: 'var(--space-1)' }}>{action}</div>}
  </div>
);

export const ErrorState: React.FC<{
  title?: string;
  message: string;
  onRetry?: () => void;
}> = ({ title = 'Unable to load section', message, onRetry }) => (
  <div
    role="alert"
    className="rm-card"
    style={{
      padding: 'var(--space-6)',
      borderLeft: '4px solid var(--color-danger)',
      display: 'flex',
      flexDirection: 'column',
      gap: 'var(--space-3)',
    }}
  >
    <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)', color: 'var(--color-danger)', fontWeight: 700 }}>
      <AlertTriangle size={18} aria-hidden="true" />
      <span>{title}</span>
    </div>
    <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)' }}>{message}</p>
    {onRetry && (
      <div>
        <Button size="sm" variant="secondary" onClick={onRetry} leftIcon={<RefreshCw size={14} />}>
          Retry
        </Button>
      </div>
    )}
  </div>
);

export const LoadingState: React.FC<{ label?: string }> = ({ label = 'Loading...' }) => (
  <div
    role="status"
    style={{
      padding: 'var(--space-8)',
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'center',
      justifyContent: 'center',
      gap: 'var(--space-3)',
      color: 'var(--color-text-secondary)',
      fontSize: 'var(--text-sm)',
    }}
  >
    <div className="spinner" aria-hidden="true" />
    <span>{label}</span>
  </div>
);
