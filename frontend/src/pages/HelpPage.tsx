import React from 'react';
import { BookOpen, ShieldCheck, Layers, Target } from 'lucide-react';
import { Card, CardHeader, EvidenceLevelBadge, GapClassificationBadge } from '../components/ui';

export const HelpPage: React.FC = () => (
  <div className="rm-reader-column" style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
    <div>
      <h1 style={{ fontSize: 'var(--text-2xl)', fontWeight: 800 }}>Methodology &amp; Platform Guide</h1>
      <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)' }}>
        Understand how ResearchMind verifies literature claims, distinguishes evidence levels, and
        guards against false research-gap claims.
      </p>
    </div>

    <Card>
      <CardHeader
        title={<span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}><Layers size={16} /> Evidence Hierarchy &amp; Passage Provenance</span>}
        subtitle="ResearchMind never upgrades abstract or metadata records to full-text claims silently."
      />
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)', fontSize: 'var(--text-sm)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <EvidenceLevelBadge level="full_text" />
          <span style={{ color: 'var(--color-text-secondary)' }}>
            Grounded directly in parsed full-text PDF sections with page and passage provenance.
          </span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <EvidenceLevelBadge level="abstract_only" />
          <span style={{ color: 'var(--color-text-secondary)' }}>
            Derived strictly from published abstract text when PDF access is unavailable.
          </span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <EvidenceLevelBadge level="metadata_only" />
          <span style={{ color: 'var(--color-text-secondary)' }}>
            Bibliographic signal only; insufficient to verify a scientific claim or gap on its own.
          </span>
        </div>
      </div>
    </Card>

    <Card>
      <CardHeader
        title={<span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}><Target size={16} /> Non-Compensatory Gap Classification Gates</span>}
        subtitle="Why strong narrative plausibility cannot override missing full-text or contradictory counterevidence."
      />
      <div style={{ display: 'flex', flexDirection: 'column', gap: 10, fontSize: 'var(--text-sm)' }}>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          <GapClassificationBadge classification="genuine_underexplored_gap" />
          <GapClassificationBadge classification="weakly_supported_gap" />
          <GapClassificationBadge classification="methodologically_inconclusive_gap" />
          <GapClassificationBadge classification="contradictory_evidence_gap" />
          <GapClassificationBadge classification="insufficient_evidence_gap" />
          <GapClassificationBadge classification="false_gap_addressed_elsewhere" />
        </div>
        <p style={{ color: 'var(--color-text-secondary)' }}>
          Each candidate gap must pass adversarial counterevidence retrieval, atomic claim
          verification against the typed evidence graph, and eight weighted coverage dimensions.
          Failures on critical gates (such as counterevidence resolution or insufficient evidence)
          cannot be averaged out by high topic relevance.
        </p>
      </div>
    </Card>

    <Card>
      <CardHeader
        title={<span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}><ShieldCheck size={16} /> Human-in-the-Loop &amp; Workflow Ownership</span>}
      />
      <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)' }}>
        When an autonomous or collaborative workflow owns a project, legacy ad-hoc mutation routes
        return <code>HTTP 409</code> to prevent silent corruption. Use the interactive{' '}
        <strong>Intervene</strong> controls to preview dependency impact and recompute affected
        downstream stages safely.
      </p>
    </Card>

    <Card>
      <CardHeader
        title={<span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}><BookOpen size={16} /> Citation Styles &amp; Finalization</span>}
      />
      <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)' }}>
        Draft reports clearly display their validation checks and remain editable before approval.
        Once finalized, a report version snapshot is permanently locked and immutable for scientific
        reproducibility.
      </p>
    </Card>
  </div>
);
