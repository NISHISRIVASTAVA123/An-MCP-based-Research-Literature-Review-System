import React from 'react';
import { BookOpen, History, Cpu, Sparkles, FlaskConical } from 'lucide-react';

interface HeaderProps {
  onNewReview: () => void;
  onOpenHistory: () => void;
  onOpenMcp: () => void;
  onOpenWorkflow?: () => void;
  activeStep: 'form' | 'strategy' | 'dashboard' | 'screening' | 'graph' | 'synthesis' | 'counterevidence' | 'verification' | 'assessment' | 'report' | 'evaluation';
  onSelectStep?: (step: 'form' | 'strategy' | 'dashboard' | 'screening' | 'graph' | 'synthesis' | 'counterevidence' | 'verification' | 'assessment' | 'report' | 'evaluation') => void;
}

const STEPS = [
  { id: 'form',            label: 'Input',          num: 1 },
  { id: 'strategy',        label: 'Strategy',       num: 2 },
  { id: 'dashboard',       label: 'Corpus',         num: 3 },
  { id: 'screening',       label: 'Screening',      num: 4 },
  { id: 'graph',           label: 'Graph',          num: 5 },
  { id: 'synthesis',       label: 'Synthesis',      num: 6 },
  { id: 'counterevidence', label: 'Counterev.',     num: 7 },
  { id: 'verification',    label: 'Verify Claims',  num: 8 },
  { id: 'assessment',      label: 'Gap Assessment', num: 9 },
  { id: 'report',          label: 'Report',         num: 10 },
  { id: 'evaluation',      label: 'Benchmark',      num: 11 },
] as const;

export const Header: React.FC<HeaderProps> = ({
  onNewReview,
  onOpenHistory,
  onOpenMcp,
  onOpenWorkflow,
  activeStep,
  onSelectStep,
}) => {
  const activeIdx = STEPS.findIndex((s) => s.id === activeStep);

  return (
    <header
      style={{
        background: 'linear-gradient(135deg, #1e1b4b 0%, #312e81 60%, #1e3a5f 100%)',
        borderBottom: '1px solid rgba(255,255,255,0.08)',
        position: 'sticky',
        top: 0,
        zIndex: 40,
        boxShadow: '0 4px 24px rgba(0,0,0,0.25)',
      }}
    >
      <div className="app-container header-bar-inner" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.65rem 1rem', padding: '0.5rem 1rem', minHeight: 64 }}>
        {/* Brand */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexShrink: 0 }}>
          <div style={{
            width: 40, height: 40, borderRadius: '0.6rem',
            background: 'linear-gradient(135deg, #6366f1, #818cf8)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            boxShadow: '0 0 0 2px rgba(129,140,248,.35)',
          }}>
            <FlaskConical size={20} color="#fff" />
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <span style={{ fontFamily: 'Sora, Inter, sans-serif', fontWeight: 800, fontSize: '1.05rem', color: '#fff', letterSpacing: '-0.01em' }}>
                ResearchMind
              </span>
              <span style={{
                fontSize: '0.65rem', fontWeight: 700, letterSpacing: '0.08em',
                background: 'rgba(168,85,247,.2)', color: '#d8b4fe',
                borderRadius: '100px', padding: '0.15rem 0.55rem',
                border: '1px solid rgba(168,85,247,.4)',
              }}>
                PHASE 9 COMPLETE
              </span>
            </div>
            <div style={{ fontSize: '0.68rem', color: 'rgba(255,255,255,0.45)', marginTop: 1 }}>
              MCP Multi-Agent Research Gap Assessment
            </div>
          </div>
        </div>

        {/* Step Indicator — center (compact horizontal scroll safe) */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.2rem', overflowX: 'auto', scrollbarWidth: 'none', minWidth: 0, flex: '1 1 240px', maxWidth: '100%' }}>
          {STEPS.map((step, i) => {
            const isDone   = i < activeIdx;
            const isActive = i === activeIdx;
            return (
              <React.Fragment key={step.id}>
                <div
                  onClick={() => onSelectStep && onSelectStep(step.id as any)}
                  style={{
                    display: 'flex', alignItems: 'center', gap: '0.3rem',
                    padding: '0.32rem 0.55rem', borderRadius: '0.45rem',
                    fontSize: '0.72rem', fontWeight: 600, whiteSpace: 'nowrap',
                    color: isActive ? '#fff' : isDone ? '#34d399' : 'rgba(255,255,255,0.42)',
                    background: isActive ? 'rgba(99,102,241,0.34)' : 'transparent',
                    cursor: onSelectStep ? 'pointer' : 'default',
                    transition: 'all 0.2s',
                  }}
                >
                  <div style={{
                    width: 18, height: 18, borderRadius: '50%',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    fontSize: '0.62rem', fontWeight: 700, flexShrink: 0,
                    background: isActive ? '#6366f1' : isDone ? '#10b981' : 'rgba(255,255,255,0.1)',
                    color: isActive || isDone ? '#fff' : 'rgba(255,255,255,0.45)',
                  }}>
                    {isDone ? '✓' : step.num}
                  </div>
                  <span>{step.label}</span>
                </div>
                {i < STEPS.length - 1 && (
                  <div style={{
                    width: 12, height: 2,
                    background: isDone ? '#10b981' : 'rgba(255,255,255,0.12)',
                    borderRadius: 2, flexShrink: 0,
                    transition: 'background 0.3s',
                  }} />
                )}
              </React.Fragment>
            );
          })}
        </div>

        {/* Actions */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexShrink: 0 }}>
          {onOpenWorkflow && (
            <button onClick={onOpenWorkflow} className="btn btn-sm" style={{
              background: 'rgba(99,102,241,0.28)', color: '#e0e7ff',
              border: '1px solid rgba(165,180,252,0.35)',
            }} title="Open Autonomous MCP Workflow Control Center (Phase 10)">
              <Sparkles size={14} />
              <span>Autonomous Run</span>
            </button>
          )}

          <button onClick={onOpenMcp} className="btn btn-sm" style={{
            background: 'rgba(255,255,255,0.08)', color: 'rgba(255,255,255,0.75)',
            border: '1px solid rgba(255,255,255,0.12)',
          }} title="Inspect MCP Agent Tools">
            <Cpu size={14} />
            <span>MCP Tools</span>
          </button>

          <button title="Open saved literature reviews and session history" onClick={onOpenHistory} className="btn btn-sm" style={{
            background: 'rgba(255,255,255,0.08)', color: 'rgba(255,255,255,0.75)',
            border: '1px solid rgba(255,255,255,0.12)',
          }}>
            <History size={14} />
            <span>History</span>
          </button>

          <button title="Start a brand-new research review from Step 1" onClick={onNewReview} className="btn btn-sm btn-primary" style={{ padding: '0.45rem 1rem' }}>
            <Sparkles size={14} />
            <span>New Review</span>
          </button>
        </div>
      </div>
    </header>
  );
};
