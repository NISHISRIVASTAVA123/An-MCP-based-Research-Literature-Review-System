import React, { createContext, useCallback, useContext, useState } from 'react';
import { WorkflowExecutionMode } from '../types/workflow';

export const PREF_STORAGE_KEY = 'rm.ui.preferences.v1';

export type SupportedCitationStyle = 'APA' | 'IEEE' | 'Harvard' | 'Vancouver';

export interface UiPreferences {
  defaultCitationStyle: SupportedCitationStyle;
  defaultExecutionMode: WorkflowExecutionMode;
  pollingIntervalMs: number;
}

export const DEFAULT_UI_PREFERENCES: UiPreferences = {
  defaultCitationStyle: 'APA',
  defaultExecutionMode: 'collaborative',
  pollingIntervalMs: 2500,
};

function normalizeCitationStyle(raw: unknown): SupportedCitationStyle {
  if (raw === 'APA' || raw === 'IEEE' || raw === 'Harvard' || raw === 'Vancouver') {
    return raw;
  }
  return 'APA';
}

function normalizeExecutionMode(raw: unknown): WorkflowExecutionMode {
  if (raw === 'autonomous' || raw === 'collaborative' || raw === 'guided') {
    return raw;
  }
  return 'collaborative';
}

function normalizePollingInterval(raw: unknown): number {
  const num = Number(raw);
  if (!Number.isFinite(num)) return 2500;
  return Math.max(1000, Math.min(15000, Math.round(num)));
}

export function loadStoredPreferences(): UiPreferences {
  try {
    const raw = window.localStorage.getItem(PREF_STORAGE_KEY);
    if (!raw) return DEFAULT_UI_PREFERENCES;
    const parsed = JSON.parse(raw);
    return {
      defaultCitationStyle: normalizeCitationStyle(parsed.defaultCitationStyle),
      defaultExecutionMode: normalizeExecutionMode(parsed.defaultExecutionMode),
      pollingIntervalMs: normalizePollingInterval(parsed.pollingIntervalMs),
    };
  } catch {
    return DEFAULT_UI_PREFERENCES;
  }
}

interface PreferencesContextValue {
  preferences: UiPreferences;
  updatePreferences: (next: Partial<UiPreferences>) => boolean;
}

const PreferencesContext = createContext<PreferencesContextValue>({
  preferences: DEFAULT_UI_PREFERENCES,
  updatePreferences: () => true,
});

export const PreferencesProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [preferences, setPreferences] = useState<UiPreferences>(loadStoredPreferences);

  const updatePreferences = useCallback((next: Partial<UiPreferences>): boolean => {
    const merged: UiPreferences = {
      defaultCitationStyle: normalizeCitationStyle(
        next.defaultCitationStyle ?? preferences.defaultCitationStyle
      ),
      defaultExecutionMode: normalizeExecutionMode(
        next.defaultExecutionMode ?? preferences.defaultExecutionMode
      ),
      pollingIntervalMs: normalizePollingInterval(
        next.pollingIntervalMs ?? preferences.pollingIntervalMs
      ),
    };
    setPreferences(merged);
    try {
      window.localStorage.setItem(PREF_STORAGE_KEY, JSON.stringify(merged));
      return true;
    } catch {
      return false;
    }
  }, [preferences]);

  return (
    <PreferencesContext.Provider value={{ preferences, updatePreferences }}>
      {children}
    </PreferencesContext.Provider>
  );
};

export function usePreferences() {
  return useContext(PreferencesContext);
}
