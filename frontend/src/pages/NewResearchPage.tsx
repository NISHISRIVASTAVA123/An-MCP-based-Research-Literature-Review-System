import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Sparkles,
  Plus,
  Trash2,
  ChevronDown,
  ChevronUp,
  Play,
  ShieldCheck,
  SlidersHorizontal,
  FolderOpen,
} from 'lucide-react';
import { createResearchRequest, startAutonomousWorkflow } from '../services/api';
import { useWorkspace } from '../context/WorkspaceContext';
import { usePreferences, SupportedCitationStyle } from '../context/PreferencesContext';
import {
  Alert,
  Button,
  Card,
  Checkbox,
  Input,
  Select,
  Textarea,
  Badge,
  useToast,
} from '../components/ui';
import { WorkflowApprovalPolicy, WorkflowExecutionMode } from '../types/workflow';

const DOMAIN_OPTIONS = [
  'Artificial Intelligence',
  'Healthcare & Clinical AI',
  'Security & Privacy',
  'Software Engineering',
  'Climate & Sustainability',
  'Robotics & Autonomous Systems',
  'Education Technology',
  'Interdisciplinary / General',
  'Other / Custom Domain',
];

const PUBLICATION_TYPE_OPTIONS = [
  { id: 'journal', label: 'Journal Article' },
  { id: 'conference', label: 'Conference Proceedings' },
  { id: 'review', label: 'Systematic Review / Survey' },
  { id: 'preprint', label: 'Preprint' },
];

const PROVIDER_OPTIONS = [
  { id: 'openalex', label: 'OpenAlex' },
  { id: 'semantic_scholar', label: 'Semantic Scholar' },
  { id: 'crossref', label: 'Crossref' },
  { id: 'arxiv', label: 'arXiv' },
];

const MODE_CARDS: {
  mode: WorkflowExecutionMode;
  policy: WorkflowApprovalPolicy;
  title: string;
  badge?: string;
  description: string;
}[] = [
  {
    mode: 'autonomous',
    policy: 'auto_draft',
    title: 'Autonomous',
    description:
      'Executes retrieval through draft report generation end-to-end via MCP, pausing only at final manuscript approval.',
  },
  {
    mode: 'collaborative',
    policy: 'collaborative',
    title: 'Collaborative',
    badge: 'Recommended',
    description:
      'Runs retrieval and synthesis automatically while pausing at strategy, screening, gaps, and final report gates.',
  },
  {
    mode: 'guided',
    policy: 'guided',
    title: 'Guided',
    description:
      'Pauses after every major stage for explicit inspection, evidence checks, and human adjustments.',
  },
];

export const NewResearchPage: React.FC = () => {
  const navigate = useNavigate();
  const { refreshProjects } = useWorkspace();
  const { preferences } = usePreferences();
  const { pushToast } = useToast();

  const [topic, setTopic] = useState('');
  const [objective, setObjective] = useState('');
  const [domain, setDomain] = useState('Artificial Intelligence');
  const [customDomain, setCustomDomain] = useState('');
  const [startYear, setStartYear] = useState(2020);
  const [endYear, setEndYear] = useState(new Date().getFullYear());
  const [questions, setQuestions] = useState<string[]>(['']);

  const [showAdvanced, setShowAdvanced] = useState(false);
  const [maxPapers, setMaxPapers] = useState(25);
  const [citationStyle, setCitationStyle] = useState<SupportedCitationStyle>(
    preferences.defaultCitationStyle
  );
  const [providers, setProviders] = useState<string[]>(['openalex', 'semantic_scholar', 'crossref', 'arxiv']);
  const [publicationTypes, setPublicationTypes] = useState<string[]>(['journal', 'conference', 'review', 'preprint']);
  const [inclusionText, setInclusionText] = useState('');
  const [exclusionText, setExclusionText] = useState('');
  const [specificDoisText, setSpecificDoisText] = useState('');

  const [executionMode, setExecutionMode] = useState<WorkflowExecutionMode>(
    preferences.defaultExecutionMode
  );
  const [checkpointPolicies, setCheckpointPolicies] = useState<Record<string, boolean>>({
    literature_retrieval: false,
    screening_and_extraction: true,
    evidence_graph: false,
    literature_synthesis: false,
    counterevidence_retrieval: false,
    claim_verification: false,
    coverage_and_gap_assessment: true,
    generate_report: true,
  });
  const [authorizeLlm, setAuthorizeLlm] = useState(false);
  const [maxLlmCalls, setMaxLlmCalls] = useState(8);
  const [maxLlmTokens, setMaxLlmTokens] = useState(32000);
  const [maxEstimatedCostUsd, setMaxEstimatedCostUsd] = useState(0);
  const [maxRuntimeSeconds, setMaxRuntimeSeconds] = useState(1800);
  const [maxProviderQueries, setMaxProviderQueries] = useState(120);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [createdRequestId, setCreatedRequestId] = useState<string | null>(null);

  const toggleProvider = (id: string) => {
    setProviders((prev) =>
      prev.includes(id) ? (prev.length > 1 ? prev.filter((p) => p !== id) : prev) : [...prev, id]
    );
  };

  const togglePublicationType = (id: string) => {
    setPublicationTypes((prev) =>
      prev.includes(id) ? (prev.length > 1 ? prev.filter((p) => p !== id) : prev) : [...prev, id]
    );
  };

  const resolvedDomain =
    domain === 'Other / Custom Domain' ? customDomain.trim() : domain;

  const updateQuestion = (index: number, value: string) => {
    setQuestions((prev) => prev.map((q, i) => (i === index ? value : q)));
  };

  const addQuestion = () => {
    if (questions.length < 8) setQuestions((prev) => [...prev, '']);
  };

  const removeQuestion = (index: number) => {
    if (questions.length > 1) {
      setQuestions((prev) => prev.filter((_, i) => i !== index));
    } else {
      setQuestions(['']);
    }
  };

  const splitLines = (text: string) =>
    text
      .split(/\n|;/)
      .map((line) => line.trim())
      .filter(Boolean);

  const validateForm = (): string | null => {
    if (topic.trim().length < 5) return 'Please enter a descriptive research topic (at least 5 characters).';
    if (objective.trim().length < 15) return 'Please state your research objective (at least 15 characters).';
    if (domain === 'Other / Custom Domain' && customDomain.trim().length < 2) {
      return 'Please specify your custom scientific domain.';
    }
    if (startYear > endYear) return 'Start year must be less than or equal to end year.';
    return null;
  };

  const handleLaunch = async (startWorkflowNow: boolean) => {
    const validationErr = validateForm();
    if (validationErr) {
      setError(validationErr);
      return;
    }

    setError(null);
    setSubmitting(true);
    let targetId = createdRequestId;

    try {
      if (!targetId) {
        const cleanQuestions = questions.map((q) => q.trim()).filter(Boolean);
        const req = await createResearchRequest({
          topic: topic.trim(),
          objective: objective.trim(),
          domain: resolvedDomain,
          start_year: startYear,
          end_year: endYear,
          max_papers: maxPapers,
          citation_style: citationStyle,
          research_questions: cleanQuestions,
          inclusion_criteria: splitLines(inclusionText),
          exclusion_criteria: splitLines(exclusionText),
          preferred_databases: providers,
          publication_types: publicationTypes,
          specific_dois: splitLines(specificDoisText),
        });
        targetId = req.id;
        setCreatedRequestId(req.id);
        await refreshProjects();
      }

      if (startWorkflowNow) {
        const selectedCard = MODE_CARDS.find((c) => c.mode === executionMode) || MODE_CARDS[1];
        await startAutonomousWorkflow(targetId, {
          execution_mode: selectedCard.mode,
          approval_policy: selectedCard.policy,
          checkpoint_policies: executionMode === 'collaborative' ? checkpointPolicies : {},
          start_immediately: true,
          background: true,
          budget: {
            authorize_llm: authorizeLlm,
            max_llm_calls: authorizeLlm ? maxLlmCalls : 0,
            max_llm_tokens: authorizeLlm ? maxLlmTokens : 0,
            max_estimated_cost_usd: authorizeLlm ? maxEstimatedCostUsd : 0,
            max_provider_queries: maxProviderQueries,
            max_total_runtime_seconds: maxRuntimeSeconds,
          },
        });
        pushToast(`Launched ${selectedCard.title} workflow run.`, 'success');
      } else {
        pushToast('Research workspace configured.', 'success');
      }

      navigate(`/projects/${targetId}`);
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to start workflow. Any created request has been preserved below.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="rm-reader-column" style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-6)' }}>
      {/* Concise Perplexity-like Hero Intro */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-2)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)', flexWrap: 'wrap' }}>
          <Badge tone="primary" icon={<Sparkles size={12} aria-hidden="true" />}>
            MCP Autonomous Scientific Review
          </Badge>
          <Badge tone="neutral">Evidence-Grounded · Counterevidence-Checked</Badge>
        </div>
        <h1 style={{ fontSize: 'var(--text-3xl)', fontWeight: 800, letterSpacing: '-0.02em' }}>
          Start a New Literature Review
        </h1>
        <p style={{ fontSize: 'var(--text-base)', color: 'var(--color-text-secondary)' }}>
          Define your topic and scientific objective once. ResearchMind retrieves multi-database
          literature, builds an evidence graph, runs adversarial counterevidence checks, and
          classifies research gaps transparently.
        </p>
      </div>

      {error && (
        <Alert
          tone="danger"
          title="Could not launch research run"
          actions={
            createdRequestId ? (
              <Button
                size="sm"
                variant="secondary"
                leftIcon={<FolderOpen size={14} />}
                onClick={() => navigate(`/projects/${createdRequestId}`)}
              >
                Open Saved Project
              </Button>
            ) : undefined
          }
        >
          {error}
          {createdRequestId && (
            <div style={{ marginTop: 4, fontSize: 'var(--text-xs)' }}>
              Your research project was already saved (ID: <code>{createdRequestId}</code>). Clicking launch
              again will start its workflow without duplicating the project.
            </div>
          )}
        </Alert>
      )}

      {/* Core Prompt Card */}
      <Card padding="lg">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void handleLaunch(true);
          }}
          style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}
        >
          <Input
            label="Research Topic"
            required
            placeholder="e.g., Federated explainable AI for early sepsis detection in ICU monitoring"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            hint="Used to construct provider queries across OpenAlex, Semantic Scholar, Crossref, and arXiv."
          />

          <Textarea
            label="Scientific Objective"
            required
            rows={3}
            placeholder="State what claims, methodologies, empirical limitations, and candidate research gaps you want evaluated..."
            value={objective}
            onChange={(e) => setObjective(e.target.value)}
          />

          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
              gap: 'var(--space-4)',
            }}
          >
            <Select
              label="Scientific Domain"
              value={domain}
              onChange={(e) => setDomain(e.target.value)}
              options={DOMAIN_OPTIONS.map((d) => ({ value: d, label: d }))}
            />
            {domain === 'Other / Custom Domain' && (
              <Input
                label="Custom Domain Name"
                required
                placeholder="e.g., Computational Materials Science"
                value={customDomain}
                onChange={(e) => setCustomDomain(e.target.value)}
              />
            )}
            <Input
              label="Start Year"
              type="number"
              min={1980}
              max={2030}
              value={startYear}
              onChange={(e) => setStartYear(Number(e.target.value) || 2020)}
            />
            <Input
              label="End Year"
              type="number"
              min={1980}
              max={2030}
              value={endYear}
              onChange={(e) => setEndYear(Number(e.target.value) || 2026)}
            />
          </div>

          {/* Research Questions */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-2)' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <span style={{ fontSize: 'var(--text-sm)', fontWeight: 600 }}>
                Research Questions (Optional)
              </span>
              <Button
                size="sm"
                variant="ghost"
                onClick={addQuestion}
                disabled={questions.length >= 8}
                leftIcon={<Plus size={14} />}
              >
                Add Question
              </Button>
            </div>
            {questions.map((q, idx) => (
              <div key={idx} style={{ display: 'flex', gap: 'var(--space-2)', alignItems: 'center' }}>
                <input
                  id={`research-question-${idx}`}
                  name={`research_question_${idx}`}
                  className="rm-input"
                  aria-label={`Research question ${idx + 1}`}
                  placeholder={`RQ${idx + 1}: e.g., How do attribution methods behave under hospital distribution shift?`}
                  value={q}
                  onChange={(e) => updateQuestion(idx, e.target.value)}
                />
                <Button
                  size="sm"
                  variant="ghost"
                  aria-label={`Remove research question ${idx + 1}`}
                  onClick={() => removeQuestion(idx)}
                >
                  <Trash2 size={14} aria-hidden="true" />
                </Button>
              </div>
            ))}
          </div>

          {/* Execution Mode Selector */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-2)' }}>
            <span style={{ fontSize: 'var(--text-sm)', fontWeight: 600 }}>Execution Policy</span>
            <div
              role="radiogroup"
              aria-label="Execution mode"
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))',
                gap: 'var(--space-3)',
              }}
            >
              {MODE_CARDS.map((card) => {
                const selected = executionMode === card.mode;
                return (
                  <button
                    key={card.mode}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() => setExecutionMode(card.mode)}
                    style={{
                      textAlign: 'left',
                      padding: 'var(--space-4)',
                      borderRadius: 'var(--radius-lg)',
                      border: selected
                        ? '2px solid var(--color-primary)'
                        : '1px solid var(--color-border)',
                      background: selected ? 'var(--color-primary-soft)' : 'var(--color-surface)',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: 6,
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 6 }}>
                      <span style={{ fontWeight: 700, fontSize: 'var(--text-sm)', color: 'var(--color-text-primary)' }}>
                        {card.title}
                      </span>
                      {card.badge && <Badge tone="primary">{card.badge}</Badge>}
                    </div>
                    <span style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)', lineHeight: 1.45 }}>
                      {card.description}
                    </span>
                  </button>
                );
              })}
            </div>

            {executionMode === 'collaborative' && (
              <div
                style={{
                  marginTop: 8,
                  padding: 'var(--space-3)',
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid var(--color-border)',
                  background: 'var(--color-surface-subtle)',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 6,
                }}
              >
                <div className="section-label">Collaborative Approval Gates</div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14 }}>
                  {Object.entries(checkpointPolicies).map(([stageKey, enabled]) => (
                    <Checkbox
                      key={stageKey}
                      label={stageKey.replace(/_/g, ' ')}
                      checked={enabled}
                      onChange={(e) =>
                        setCheckpointPolicies((prev) => ({ ...prev, [stageKey]: e.target.checked }))
                      }
                    />
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Budget / AI Policy */}
          <div
            style={{
              padding: 'var(--space-4)',
              borderRadius: 'var(--radius-lg)',
              border: '1px solid var(--color-border)',
              background: 'var(--color-surface-subtle)',
              display: 'flex',
              flexDirection: 'column',
              gap: 'var(--space-3)',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 600, fontSize: 'var(--text-sm)' }}>
              <ShieldCheck size={16} style={{ color: 'var(--color-primary)' }} aria-hidden="true" />
              Model Execution &amp; Budget Guardrails
            </div>
            <Checkbox
              label="Authorize hosted LLM assistance (Groq / configured provider)"
              description="Unchecked uses deterministic scientific rules at zero token cost. Checked requires valid provider credentials and adheres strictly to your max call/token/cost caps."
              checked={authorizeLlm}
              onChange={(e) => setAuthorizeLlm(e.target.checked)}
            />
            {authorizeLlm && (
              <Alert tone="warning" title="External LLM Data-Sharing Disclosure">
                Enabling hosted LLM calls transmits selected research topics, abstracts, and
                candidate gap statements to your configured remote LLM API within your strict cap.
              </Alert>
            )}
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))',
                gap: 'var(--space-3)',
              }}
            >
              <Input
                label="Max Provider Queries"
                type="number"
                min={20}
                max={1000}
                value={maxProviderQueries}
                onChange={(e) => setMaxProviderQueries(Number(e.target.value) || 120)}
              />
              <Input
                label="Max Total Runtime (sec)"
                type="number"
                min={60}
                max={7200}
                value={maxRuntimeSeconds}
                onChange={(e) => setMaxRuntimeSeconds(Number(e.target.value) || 1800)}
              />
              {authorizeLlm && (
                <>
                  <Input
                    label="Max Authorized LLM Calls"
                    type="number"
                    min={1}
                    max={50}
                    value={maxLlmCalls}
                    onChange={(e) => setMaxLlmCalls(Number(e.target.value) || 8)}
                  />
                  <Input
                    label="Max LLM Tokens"
                    type="number"
                    min={1000}
                    max={500000}
                    value={maxLlmTokens}
                    onChange={(e) => setMaxLlmTokens(Number(e.target.value) || 32000)}
                  />
                  <Input
                    label="Max Est. Cost (USD)"
                    type="number"
                    step="0.01"
                    min={0}
                    max={25}
                    value={maxEstimatedCostUsd}
                    onChange={(e) => setMaxEstimatedCostUsd(Number(e.target.value) || 0)}
                  />
                </>
              )}
            </div>
          </div>

          {/* Expandable Advanced Scope & Providers */}
          <div style={{ borderTop: '1px solid var(--color-border)', paddingTop: 'var(--space-3)' }}>
            <button
              type="button"
              onClick={() => setShowAdvanced((s) => !s)}
              aria-expanded={showAdvanced}
              style={{
                background: 'transparent',
                border: 'none',
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
                fontSize: 'var(--text-sm)',
                fontWeight: 600,
                color: 'var(--color-primary)',
                padding: 0,
              }}
            >
              <SlidersHorizontal size={15} aria-hidden="true" />
              <span>Advanced Criteria, Academic Providers &amp; Citation Style</span>
              {showAdvanced ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
            </button>

            {showAdvanced && (
              <div style={{ marginTop: 'var(--space-4)', display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
                <div>
                  <span style={{ fontSize: 'var(--text-xs)', fontWeight: 700, color: 'var(--color-text-secondary)', display: 'block', marginBottom: 8 }}>
                    Academic Literature Providers
                  </span>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-4)' }}>
                    {PROVIDER_OPTIONS.map((prov) => (
                      <Checkbox
                        key={prov.id}
                        label={prov.label}
                        checked={providers.includes(prov.id)}
                        onChange={() => toggleProvider(prov.id)}
                      />
                    ))}
                  </div>
                </div>

                <div>
                  <span style={{ fontSize: 'var(--text-xs)', fontWeight: 700, color: 'var(--color-text-secondary)', display: 'block', marginBottom: 8 }}>
                    Accepted Publication Types
                  </span>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-4)' }}>
                    {PUBLICATION_TYPE_OPTIONS.map((pt) => (
                      <Checkbox
                        key={pt.id}
                        label={pt.label}
                        checked={publicationTypes.includes(pt.id)}
                        onChange={() => togglePublicationType(pt.id)}
                      />
                    ))}
                  </div>
                </div>

                <div
                  style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
                    gap: 'var(--space-4)',
                  }}
                >
                  <Input
                    label="Max Candidate Papers"
                    type="number"
                    min={5}
                    max={100}
                    value={maxPapers}
                    onChange={(e) => setMaxPapers(Number(e.target.value) || 25)}
                  />
                  <Select
                    label="Citation Style"
                    value={citationStyle}
                    onChange={(e) => setCitationStyle(e.target.value as SupportedCitationStyle)}
                    options={[
                      { value: 'APA', label: 'APA 7th Edition' },
                      { value: 'IEEE', label: 'IEEE' },
                      { value: 'Harvard', label: 'Harvard' },
                      { value: 'Vancouver', label: 'Vancouver' },
                    ]}
                  />
                </div>

                <div
                  style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))',
                    gap: 'var(--space-4)',
                  }}
                >
                  <Textarea
                    label="Inclusion Criteria (one per line)"
                    rows={2}
                    placeholder="Peer-reviewed empirical evaluations; clinical dataset validation"
                    value={inclusionText}
                    onChange={(e) => setInclusionText(e.target.value)}
                  />
                  <Textarea
                    label="Exclusion Criteria (one per line)"
                    rows={2}
                    placeholder="Non-English abstracts without benchmark results; editorials"
                    value={exclusionText}
                    onChange={(e) => setExclusionText(e.target.value)}
                  />
                </div>

                <Input
                  label="Specific Seed DOIs (Optional, one per line or semicolon)"
                  placeholder="10.1145/3442188.3445922"
                  value={specificDoisText}
                  onChange={(e) => setSpecificDoisText(e.target.value)}
                />
              </div>
            )}
          </div>

          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 'var(--space-3)',
              flexWrap: 'wrap',
              paddingTop: 'var(--space-2)',
            }}
          >
            <Button
              variant="secondary"
              disabled={submitting}
              onClick={() => void handleLaunch(false)}
            >
              Save Workspace Only
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="lg"
              loading={submitting}
              leftIcon={<Play size={16} />}
            >
              Start Research Workflow
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
};
