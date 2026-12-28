// * ==============================================================================
// *                         UI Settings Context
// * ==============================================================================

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  applyUiSettings,
  DEFAULT_UI_SETTINGS,
  loadUiSettings,
  type UiSettings,
} from "@/lib/themeEngine";

interface UiSettingsContextValue {
  settings: UiSettings;
  updateSettings: (patch: Partial<UiSettings>) => void;
  toggleMode: () => void;
  resetSettings: () => void;
}

const UiSettingsContext = createContext<UiSettingsContextValue | null>(null);

export function UiSettingsProvider({ children }: { children: React.ReactNode }) {
  const [settings, setSettings] = useState<UiSettings>(() => {
    const initial = loadUiSettings();
    applyUiSettings(initial);
    return initial;
  });

  useEffect(() => {
    applyUiSettings(settings);
  }, [settings]);

  const updateSettings = useCallback((patch: Partial<UiSettings>) => {
    setSettings((prev) => ({ ...prev, ...patch }));
  }, []);

  const toggleMode = useCallback(() => {
    setSettings((prev) => ({ ...prev, mode: prev.mode === "dark" ? "light" : "dark" }));
  }, []);

  const resetSettings = useCallback(() => {
    setSettings(DEFAULT_UI_SETTINGS);
  }, []);

  return (
    <UiSettingsContext.Provider value={{ settings, updateSettings, toggleMode, resetSettings }}>
      {children}
    </UiSettingsContext.Provider>
  );
}

export function useUiSettings(): UiSettingsContextValue {
  const ctx = useContext(UiSettingsContext);
  if (!ctx) {
    throw new Error("useUiSettings must be used within UiSettingsProvider");
  }
  return ctx;
}
