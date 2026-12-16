import { createContext, use, useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { en, type Dictionary, type Key } from "../i18n/en";
import { ar, de, fr } from "../i18n/others";
import { api } from "../services/api";
import type { Capabilities, Mode, Policy, RedactionStyle } from "../types";

export const LANGUAGES = { en: "English", fr: "Français", de: "Deutsch", ar: "العربية" } as const;
export type Language = keyof typeof LANGUAGES;
const DICTIONARIES: Record<Language, Dictionary> = { en, fr, de, ar };

/** Interface preferences only. Nothing about analysed content is ever stored in the browser. */
interface Preferences {
  theme: "dark" | "light";
  language: Language;
  policy: string;
  mode: Mode;
  style: RedactionStyle;
  padding: number;
}
const DEFAULTS: Preferences = { theme: "dark", language: "en", policy: "default", mode: "intelligent", style: "opaque", padding: 3 };
const STORAGE = "privacy-mirror.preferences";

function load(): Preferences {
  try {
    const saved = { ...DEFAULTS, ...(JSON.parse(localStorage.getItem(STORAGE) ?? "{}") as Partial<Preferences>) };
    return saved.language in LANGUAGES ? saved : DEFAULTS;
  } catch {
    return DEFAULTS; // unreadable preferences: start from the defaults
  }
}

interface AppState {
  prefs: Preferences;
  setPrefs: (p: Partial<Preferences>) => void;
  t: (key: Key) => string;
  capabilities: Capabilities | null;
  policies: Policy[];
  online: boolean | null;
  refresh: () => Promise<void>;
}
const Context = createContext<AppState | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [prefs, set] = useState(load);
  const [capabilities, setCapabilities] = useState<Capabilities | null>(null);
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [online, setOnline] = useState<boolean | null>(null);

  const setPrefs = useCallback((p: Partial<Preferences>) => set((old) => ({ ...old, ...p })), []);
  useEffect(() => localStorage.setItem(STORAGE, JSON.stringify(prefs)), [prefs]);

  const refresh = useCallback(async () => {
    const offline = () => setOnline(false); // shown in the sidebar
    // Not awaited: without Ollama the status takes two seconds, and a saved policy must appear at once.
    void api.capabilities().then(setCapabilities, offline);
    try {
      setPolicies(await api.policies());
      setOnline(true);
    } catch {
      offline();
    }
  }, []);

  useEffect(() => {
    const first = setTimeout(() => void refresh(), 0);
    const timer = setInterval(() => void refresh(), 20_000);
    return () => {
      clearTimeout(first);
      clearInterval(timer);
    };
  }, [refresh]);

  useEffect(() => {
    const root = document.documentElement;
    root.dataset.theme = prefs.theme;
    root.lang = prefs.language;
    root.dir = prefs.language === "ar" ? "rtl" : "ltr";
  }, [prefs.theme, prefs.language]);

  const value = useMemo<AppState>(() => {
    const known = policies.length === 0 || policies.some((p) => p.id === prefs.policy);
    return {
      prefs: known ? prefs : { ...prefs, policy: "default" }, // the selected custom policy was deleted
      setPrefs, capabilities, policies, online, refresh,
      t: (key) => DICTIONARIES[prefs.language][key] ?? en[key],
    };
  }, [prefs, setPrefs, capabilities, policies, online, refresh]);
  return <Context value={value}>{children}</Context>;
}

export function useApp(): AppState {
  const value = use(Context);
  if (!value) throw new Error("useApp needs AppProvider");
  return value;
}
