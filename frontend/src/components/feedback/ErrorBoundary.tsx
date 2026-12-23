import React from 'react';
import { AlertTriangle, RotateCcw, Home, ChevronDown, ChevronUp } from 'lucide-react';

interface ErrorBoundaryProps {
  title?: string;
  onReset?: () => void;
  onNavigateHome?: () => void;
  children: React.ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  error: Error | null;
  showDetails: boolean;
}

export class ErrorBoundary extends React.Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, error: null, showDetails: false };
  }

  static getDerivedStateFromError(error: Error): Partial<ErrorBoundaryState> {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error): void {
    console.error('ResearchMind ErrorBoundary caught render error:', error.message);
  }

  handleRetry = () => {
    this.setState({ hasError: false, error: null, showDetails: false });
    this.props.onReset?.();
  };

  render() {
    if (!this.state.hasError) {
      return this.props.children;
    }

    const message = this.state.error?.message || 'An unexpected rendering issue occurred in this view.';

    return (
      <div
        role="alert"
        style={{
          background: 'var(--color-surface, #ffffff)',
          border: '1px solid var(--color-border, #e2e8f0)',
          borderRadius: '0.75rem',
          padding: '2rem',
          maxWidth: 620,
          margin: '2rem auto',
          display: 'flex',
          flexDirection: 'column',
          gap: '1rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.75rem' }}>
          <div
            style={{
              width: 36,
              height: 36,
              borderRadius: '0.5rem',
              background: '#fef2f2',
              color: '#b91c1c',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
            }}
          >
            <AlertTriangle size={18} />
          </div>
          <div>
            <h2 style={{ fontFamily: 'Sora, sans-serif', fontSize: '1.05rem', fontWeight: 700, color: '#0f172a', marginBottom: '0.25rem' }}>
              {this.props.title || 'This workspace view encountered an error'}
            </h2>
            <p style={{ fontSize: '0.875rem', color: '#475569', lineHeight: 1.5 }}>
              Your backend project data and workflow state remain safely persisted. You can retry loading this section or return to the overview.
            </p>
          </div>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.625rem' }}>
          <button
            type="button"
            onClick={this.handleRetry}
            className="btn btn-primary btn-sm"
            style={{ gap: '0.4rem' }}
          >
            <RotateCcw size={14} />
            <span>Retry View</span>
          </button>
          {this.props.onNavigateHome && (
            <button
              type="button"
              onClick={this.props.onNavigateHome}
              className="btn btn-outline btn-sm"
              style={{ gap: '0.4rem' }}
            >
              <Home size={14} />
              <span>Return to Overview</span>
            </button>
          )}
          <button
            type="button"
            onClick={() => this.setState((s) => ({ showDetails: !s.showDetails }))}
            className="btn btn-ghost btn-sm"
            style={{ gap: '0.35rem', marginLeft: 'auto' }}
          >
            {this.state.showDetails ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
            <span>{this.state.showDetails ? 'Hide Technical Details' : 'Show Technical Details'}</span>
          </button>
        </div>

        {this.state.showDetails && (
          <pre
            style={{
              margin: 0,
              padding: '0.75rem 1rem',
              borderRadius: '0.5rem',
              background: '#f8fafc',
              border: '1px solid #e2e8f0',
              fontFamily: 'JetBrains Mono, monospace',
              fontSize: '0.75rem',
              color: '#334155',
              whiteSpace: 'pre-wrap',
              wordBreak: 'break-word',
            }}
          >
            {message}
          </pre>
        )}
      </div>
    );
  }
}
