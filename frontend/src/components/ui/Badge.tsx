import React from 'react';

export type BadgeTone = 'neutral' | 'primary' | 'success' | 'warning' | 'danger' | 'info';

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  tone?: BadgeTone;
  icon?: React.ReactNode;
}

const TONE_CLASS: Record<BadgeTone, string> = {
  neutral: 'rm-badge-neutral',
  primary: 'rm-badge-primary',
  success: 'rm-badge-success',
  warning: 'rm-badge-warning',
  danger: 'rm-badge-danger',
  info: 'rm-badge-info',
};

export const Badge: React.FC<BadgeProps> = ({
  tone = 'neutral',
  icon,
  className = '',
  children,
  ...rest
}) => (
  <span className={`rm-badge ${TONE_CLASS[tone]} ${className}`.trim()} {...rest}>
    {icon}
    {children}
  </span>
);
