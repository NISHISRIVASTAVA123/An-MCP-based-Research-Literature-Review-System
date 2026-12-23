import React from 'react';
import { AlertCircle, CheckCircle2, Info, AlertTriangle, X } from 'lucide-react';

export type AlertTone = 'info' | 'success' | 'warning' | 'danger';

export interface AlertProps {
  tone?: AlertTone;
  title?: React.ReactNode;
  children: React.ReactNode;
  actions?: React.ReactNode;
  onDismiss?: () => void;
}

const ALERT_STYLES: Record<AlertTone, { bg: string; border: string; text: string; Icon: React.ElementType }> = {
  info: {
    bg: 'var(--color-info-soft)',
    border: 'var(--color-info-border)',
    text: 'var(--color-info)',
    Icon: Info,
  },
  success: {
    bg: 'var(--color-success-soft)',
    border: 'var(--color-success-border)',
    text: 'var(--color-success)',
    Icon: CheckCircle2,
  },
  warning: {
    bg: 'var(--color-warning-soft)',
    border: 'var(--color-warning-border)',
    text: 'var(--color-warning)',
    Icon: AlertTriangle,
  },
  danger: {
    bg: 'var(--color-danger-soft)',
    border: 'var(--color-danger-border)',
    text: 'var(--color-danger)',
    Icon: AlertCircle,
  },
};

export const Alert: React.FC<AlertProps> = ({
  tone = 'info',
  title,
  children,
  actions,
  onDismiss,
}) => {
  const { bg, border, text, Icon } = ALERT_STYLES[tone];
  return (
    <div
      role={tone === 'danger' || tone === 'warning' ? 'alert' : 'status'}
      style={{
        background: bg,
        border: `1px solid ${border}`,
        borderLeft: `4px solid ${text}`,
        borderRadius: 'var(--radius-md)',
        padding: 'var(--space-3) var(--space-4)',
        display: 'flex',
        alignItems: 'flex-start',
        gap: 'var(--space-3)',
        color: text,
      }}
    >
      <Icon size={18} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
      <div style={{ flex: 1, minWidth: 0 }}>
        {title && <div style={{ fontWeight: 700, fontSize: 'var(--text-sm)', marginBottom: 2 }}>{title}</div>}
        <div style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-primary)' }}>{children}</div>
        {actions && <div style={{ marginTop: 'var(--space-2)', display: 'flex', gap: 'var(--space-2)', flexWrap: 'wrap' }}>{actions}</div>}
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss notification"
          style={{
            background: 'transparent',
            border: 'none',
            color: text,
            padding: 4,
            display: 'inline-flex',
          }}
        >
          <X size={15} aria-hidden="true" />
        </button>
      )}
    </div>
  );
};
