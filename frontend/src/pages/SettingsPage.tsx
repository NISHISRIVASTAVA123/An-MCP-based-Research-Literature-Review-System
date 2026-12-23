import React, { useEffect, useState } from 'react';
import { Settings as SettingsIcon, ShieldAlert, CheckCircle2 } from 'lucide-react';
import { getLiveLlmStatus } from '../services/api';
import { Alert, Badge, Button, Card, CardHeader, Select, useToast } from '../components/ui';

const PREF_KEY = 'rm.ui.preferences.v1';

interface UiPreferences {
  defaultCitationStyle: string;
  defaultExecutionMode: string;
  pollingIntervalMs: number;
}

const DEFAULT_PREFS: UiPreferences = {
  defaultCitationStyle: 'APA',
  defaultExecutionMode: 'collaborative',
  pollingIntervalMs: 2500,
};

export const SettingsPage: React.FC = () => {
  const { pushToast } = useToast();
  const [prefs, setPrefs] = useState<UiPreferences>(() => {
    try {
      const raw = window.localStorage.getItem(PREF_KEY);
      return raw ? { ...DEFAULT_PREFS, ...JSON.parse(raw) } : DEFAULT_PREFS;
    } catch {
      return DEFAULT_PREFS;
    }
  });
  const [llmStatus, setLlmStatus] = useState<{
    configured?: boolean;
    model?: string;
    provider?: string;
  } | null>(null);

  useEffect(() => {
    getLiveLlmStatus()
      .then((res) => setLlmStatus(res as any))
      .catch(() => setLlmStatus(null));
  }, []);

  const savePrefs = () => {
    try {
      window.localStorage.setItem(PREF_KEY, JSON.stringify(prefs));
      pushToast('Browser workspace preferences saved locally.', 'success');
    } catch {
      pushToast('Unable to access browser local storage.', 'danger');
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
          subtitle="Stored in your browser localStorage for new review defaults."
        />
        <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)' }}>
          <Select
            label="Default Citation Style"
            value={prefs.defaultCitationStyle}
            onChange={(e) => setPrefs((p) => ({ ...p, defaultCitationStyle: e.target.value }))}
            options={[
              { value: 'APA', label: 'APA 7th' },
              { value: 'IEEE', label: 'IEEE' },
              { value: 'ACM', label: 'ACM' },
              { value: 'Springer', label: 'Springer LNCS' },
            ]}
          />
          <Select
            label="Preferred Workflow Mode"
            value={prefs.defaultExecutionMode}
            onChange={(e) => setPrefs((p) => ({ ...p, defaultExecutionMode: e.target.value }))}
            options={[
              { value: 'collaborative', label: 'Collaborative (Recommended)' },
              { value: 'autonomous', label: 'Autonomous' },
              { value: 'guided', label: 'Guided' },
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
          subtitle="Configured server-side; requires explicit per-run authorization before any paid/live requests execute."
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
