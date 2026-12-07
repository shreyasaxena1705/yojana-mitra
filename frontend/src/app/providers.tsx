import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import { TRANSLATIONS, type Lang, type Messages } from "@/i18n";
import { langStore, refreshSession, tokenStore } from "@/services/apiClient";
import { auth as authApi, meta } from "@/services/endpoints";
import type { ServerStatus, User, Vocab } from "@/types/api";

/* ---------------- Language ---------------- */
const LANG_KEY = "ym-lang";
function readStoredLang(): Lang {
  try {
    return localStorage.getItem(LANG_KEY) === "hi" ? "hi" : "en";
  } catch {
    return "en";
  }
}

interface LanguageCtx { lang: Lang; t: Messages; setLang: (l: Lang) => void }
const LanguageContext = createContext<LanguageCtx>({ lang: "en", t: TRANSLATIONS.en, setLang: () => {} });

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(() => {
    const initial = readStoredLang();
    langStore.set(initial);
    return initial;
  });

  useEffect(() => {
    langStore.set(lang);
    document.documentElement.lang = lang;
    try { localStorage.setItem(LANG_KEY, lang); } catch { /* ignore */ }
  }, [lang]);

  const setLang = useCallback((next: Lang) => {
    langStore.set(next);
    setLangState(next);
  }, []);

  const value = useMemo(() => ({ lang, t: TRANSLATIONS[lang], setLang }), [lang, setLang]);
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

export const useLanguage = () => useContext(LanguageContext);

/* ---------------- Auth ---------------- */
interface AuthCtx {
  user: User | null; ready: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (name: string, email: string, password: string, confirm: string, preferredLanguage?: Lang) => Promise<User>;
  logout: () => Promise<void>;
  setUser: (u: User | null) => void;
}
const AuthContext = createContext<AuthCtx | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const { lang, setLang } = useLanguage();
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    tokenStore.onExpired(() => { tokenStore.set(null); setUser(null); });
    refreshSession().then((r) => {
      const u = r?.user ?? null;
      if (u?.preferred_language === "hi" || u?.preferred_language === "en") setLang(u.preferred_language);
      setUser(u);
      setReady(true);
    });
  }, [setLang]);

  const login = useCallback(async (email: string, password: string) => {
    const r = await authApi.login({ email, password });
    tokenStore.set(r.access_token);
    if (r.user.preferred_language === "hi" || r.user.preferred_language === "en") setLang(r.user.preferred_language);
    setUser(r.user);
    return r.user;
  }, [setLang]);
  const register = useCallback(async (name: string, email: string, password: string, confirm: string, preferredLanguage?: Lang) => {
    const chosen = preferredLanguage ?? lang;
    const r = await authApi.register({ name, email, password, confirm_password: confirm, preferred_language: chosen });
    tokenStore.set(r.access_token);
    setLang(r.user.preferred_language === "hi" || r.user.preferred_language === "en" ? r.user.preferred_language : chosen);
    setUser(r.user);
    return r.user;
  }, [lang, setLang]);
  const logout = useCallback(async () => {
    try { await authApi.logout(); } finally { tokenStore.set(null); setUser(null); }
  }, []);

  const value = useMemo(() => ({ user, ready, login, register, logout, setUser }), [user, ready, login, register, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth outside AuthProvider");
  return ctx;
}

/* ---------------- Vocabulary (labels for codes) ---------------- */
interface VocabCtx { vocab: Vocab | null; status: ServerStatus | null; label: (group: keyof Vocab, code?: string | null) => string }
const VocabContext = createContext<VocabCtx>({ vocab: null, status: null, label: (_g, c) => c ?? "" });

export function VocabProvider({ children }: { children: ReactNode }) {
  const { lang, t } = useLanguage();
  const [vocab, setVocab] = useState<Vocab | null>(null);
  const [status, setStatus] = useState<ServerStatus | null>(null);
  useEffect(() => {
    meta.vocab(lang).then(setVocab).catch(() => setVocab(null));
  }, [lang]);
  useEffect(() => {
    meta.status().then(setStatus).catch(() => setStatus(null));
  }, []);
  const label = useCallback((group: keyof Vocab, code?: string | null) =>
    (code ? vocab?.[group]?.[code] ?? code : t.ui.notProvided), [vocab, t.ui.notProvided]);
  return <VocabContext.Provider value={{ vocab, status, label }}>{children}</VocabContext.Provider>;
}
export const useVocab = () => useContext(VocabContext);

/* ---------------- Toasts ---------------- */
type Toast = { id: number; text: string; tone: "success" | "error" };
const ToastContext = createContext<(text: string, tone?: Toast["tone"]) => void>(() => {});

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const next = useRef(1);
  const push = useCallback((text: string, tone: Toast["tone"] = "success") => {
    const id = next.current++;
    setToasts((t) => [...t, { id, text, tone }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4500);
  }, []);
  return (
    <ToastContext.Provider value={push}>
      {children}
      <div aria-live="polite" className="fixed bottom-4 left-1/2 z-50 flex -translate-x-1/2 flex-col gap-2">
        {toasts.map((t) => (
          <div key={t.id} role="status"
            className={`rounded-control px-4 py-2.5 text-sm font-medium text-white shadow-lg ${t.tone === "success" ? "bg-ink" : "bg-danger"}`}>
            {t.text}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}
export const useToast = () => useContext(ToastContext);
