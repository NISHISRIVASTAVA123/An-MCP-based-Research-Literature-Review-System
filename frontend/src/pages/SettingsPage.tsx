import React, { useEffect, useState } from 'react';
import { Settings as SettingsIcon, ShieldAlert, CheckCircle2 } from 'lucide-react';
import { getLiveLlmStatus } from '../services/api';
import { SupportedCitationStyle, usePreferences } from '../context/PreferencesContext';
import { WorkflowExecutionMode } from '../types/workflow';
import { Alert, Badge, Button, Card, CardHeader, Select, useToast } from '../components/ui';

export const SettingsPage: React.FC = () => {
  const { pushToast } = useToast();
  const { preferences, updatePreferences } = usePreferences();

  const [citationStyle, setCitationStyle] = useState<SupportedCitationStyle>(
    preferences.defaultCitationStyle
  );
  const [executionMode, setExecutionMode] = useState<WorkflowExecutionMode>(
    preferences.defaultExecutionMode
  );
  const [pollingIntervalMs, setPollingIntervalMs] = useState<number>(preferences.pollingIntervalMs);

  const [llmStatus, setLlmStatus] = useState<{
    configured?: boolean;
    model?: string;
    provider?: string;
  } | null>(null);

  useEffect(() => {
    setCitationStyle(preferences.defaultCitationStyle);
    setExecutionMode(preferences.defaultExecutionMode);
    setPollingIntervalMs(preferences.pollingIntervalMs);
  }, [preferences]);

  useEffect(() => {
    getLiveLlmStatus()
      .then((res) => setLlmStatus(res as any))
      .catch(() => setLlmStatus(null));
  }, []);

  const savePrefs = () => {
    const saved = updatePreferences({
      defaultCitationStyle: citationStyle,
      defaultExecutionMode: executionMode,
      pollingIntervalMs,
    });
    if (saved) {
      pushToast('Browser workspace preferences saved and applied to New Research & Polling.', 'success');
    } else {
      pushToast('Applied in session, though browser localStorage could not persist.', 'warning' as any);
    }
  };

  return (
    <div className="rm-reader-column" style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
      <div>
        <h1 style={{ fontSize: 'var(--text-2xl)', fontWeight: 800 }}>Workspace Settings</h1>
        <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)' }}>
          Manage browser UI defaults and inspect backend model configuration status.
        </p>
      </div>

      <Alert tone="info" title="Security & Server Configuration Boundary">
        API keys, Groq/provider credentials, SQLite paths, and LLM budget enforcement live solely on
        the FastAPI backend (`.env`). The browser never stores or transmits raw provider keys.
      </Alert>

      <Card>
        <CardHeader
          title={
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
              <SettingsIcon size={16} /> Local Interface Preferences
            </span>
          }
          subtitle="Stored in browser localStorage (rm.ui.preferences.v1) and applied automatically to new review defaults and active workflow polling."
        />
        <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
          <Select
            label="Default Citation Style"
            value={citationStyle}
            onChange={(e) => setCitationStyle(e.target.value as SupportedCitationStyle)}
            options={[
              { value: 'APA', label: 'APA 7th Edition' },
              { value: 'IEEE', label: 'IEEE' },
              { value: 'Harvard', label: 'Harvard' },
              { value: 'Vancouver', label: 'Vancouver' },
            ]}
          />
          <Select
            label="Preferred Workflow Mode"
            value={executionMode}
            onChange={(e) => setExecutionMode(e.target.value as WorkflowExecutionMode)}
            options={[
              { value: 'collaborative', label: 'Collaborative (Recommended)' },
              { value: 'autonomous', label: 'Autonomous' },
              { value: 'guided', label: 'Guided' },
            ]}
          />
          <Select
            label="Live Workflow Polling Cadence"
            value={String(pollingIntervalMs)}
            onChange={(e) => setPollingIntervalMs(Number(e.target.value) || 2500)}
            options={[
              { value: '1500', label: 'Fast (Every 1.5s)' },
              { value: '2500', label: 'Standard (Every 2.5s)' },
              { value: '5000', label: 'Relaxed (Every 5s)' },
              { value: '10000', label: 'Low Bandwidth (Every 10s)' },
            ]}
          />
          <div>
            <Button variant="primary" size="sm" onClick={savePrefs}>
              Save Browser Preferences
            </Button>
          </div>
        </div>
      </Card>

      <Card>
        <CardHeader
          title="Hosted LLM Provider Status (Read-Only Backend Report)"
          subtitle="Configured server-side; requires explicit per-run authorization before any live requests execute."
        />
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          {llmStatus?.configured ? (
            <Badge tone="success" icon={<CheckCircle2 size={12} />}>
              Provider Configured ({llmStatus.provider || 'Groq'} · {llmStatus.model || 'active'})
            </Badge>
          ) : (
            <Badge tone="neutral" icon={<ShieldAlert size={12} />}>
              Deterministic Rule Mode Active / Provider Key Not Exposed
            </Badge>
          )}
        </div>
      </Card>
    </div>
  );
};
