import React from 'react';
import { Card } from './Card';

export interface MetricCardProps {
  label: React.ReactNode;
  value: React.ReactNode;
  hint?: React.ReactNode;
  accentColor?: string;
  onClick?: () => void;
}

export const MetricCard: React.FC<MetricCardProps> = ({
  label,
  value,
  hint,
  accentColor = 'var(--color-primary)',
  onClick,
}) => {
  const inner = (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <span
        style={{
          fontSize: '0.7rem',
          fontWeight: 700,
          letterSpacing: '0.07em',
          textTransform: 'uppercase',
          color: 'var(--color-text-muted)',
        }}
      >
        {label}
      </span>
      <span
        style={{
          fontFamily: 'var(--font-mono)',
          fontSize: 'var(--text-2xl)',
          fontWeight: 800,
          color: accentColor,
          lineHeight: 1.15,
        }}
      >
        {value}
      </span>
      {hint && <span style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)' }}>{hint}</span>}
    </div>
  );

  if (onClick) {
    return (
      <Card interactive padding="sm" style={{ padding: 'var(--space-4)' }}>
        <button
          type="button"
          onClick={onClick}
          style={{
            background: 'transparent',
            border: 'none',
            padding: 0,
            textAlign: 'left',
            width: '100%',
          }}
        >
          {inner}
        </button>
      </Card>
    );
  }

  return (
    <Card padding="sm" style={{ padding: 'var(--space-4)' }}>
      {inner}
    </Card>
  );
};
