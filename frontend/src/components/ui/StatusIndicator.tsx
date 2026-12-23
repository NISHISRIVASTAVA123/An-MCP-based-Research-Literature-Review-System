import React from 'react';
import {
  CheckCircle2,
  Clock,
  AlertTriangle,
  XCircle,
  Loader2,
  PauseCircle,
  ShieldAlert,
} from 'lucide-react';
import { Badge, BadgeTone } from './Badge';

export type StatusKind =
  | 'running'
  | 'completed'
  | 'paused'
  | 'waiting'
  | 'warning'
  | 'error'
  | 'idle';

export interface StatusIndicatorProps {
  kind: StatusKind;
  label: string;
  title?: string;
}

const STATUS_META: Record<StatusKind, { tone: BadgeTone; Icon: React.ElementType; spin?: boolean }> = {
  running: { tone: 'primary', Icon: Loader2, spin: true },
  completed: { tone: 'success', Icon: CheckCircle2 },
  paused: { tone: 'warning', Icon: PauseCircle },
  waiting: { tone: 'info', Icon: Clock },
  warning: { tone: 'warning', Icon: AlertTriangle },
  error: { tone: 'danger', Icon: XCircle },
  idle: { tone: 'neutral', Icon: ShieldAlert },
};

export const StatusIndicator: React.FC<StatusIndicatorProps> = ({ kind, label, title }) => {
  const { tone, Icon, spin } = STATUS_META[kind];
  return (
    <Badge
      tone={tone}
      title={title}
      icon={<Icon size={12} aria-hidden="true" style={spin ? { animation: 'spin 1s linear infinite' } : undefined} />}
    >
      {label}
    </Badge>
  );
};
