import React from 'react';

export const Skeleton: React.FC<{ width?: string | number; height?: string | number; style?: React.CSSProperties }> = ({
  width = '100%',
  height = 16,
  style,
}) => (
  <div
    aria-hidden="true"
    className="rm-skeleton"
    style={{ width, height, ...style }}
  />
);

export const SkeletonCard: React.FC<{ lines?: number }> = ({ lines = 3 }) => (
  <div
    className="rm-card"
    aria-hidden="true"
    style={{ padding: 'var(--space-5)', display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}
  >
    <Skeleton width="42%" height={18} />
    {Array.from({ length: lines }).map((_, idx) => (
      <Skeleton key={idx} width={`${92 - idx * 14}%`} height={13} />
    ))}
  </div>
);
