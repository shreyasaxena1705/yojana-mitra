import { useState, type ReactNode } from "react";
import { Link, NavLink, Navigate, Outlet, useLocation, useNavigate } from "react-router-dom";

import { useAuth, useLanguage } from "@/app/providers";
import { PageLoading } from "@/components/ui";
import type { Lang } from "@/i18n";
import { me } from "@/services/endpoints";
import { cx } from "@/utils/format";

export function Logo({ light }: { light?: boolean }) {
  const { t } = useLanguage();
  return (
    <Link to="/" className={cx("flex items-center gap-3 tracking-tight", light ? "text-white" : "text-ink")}>
      <svg viewBox="0 0 36 36" className="size-9 shrink-0" aria-hidden>
        <rect width="36" height="36" rx="6" fill={light ? "#fff" : "#0B4F8A"} />
        <path d="M10 18.5l5 5L26 12.5" fill="none" stroke="#FF7A1A" strokeWidth="3.4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <span className="flex flex-col leading-tight">
        <span className="text-xl font-extrabold">{t.brandName}</span>
        {!light && <span className="hidden text-[0.72rem] font-medium text-muted sm:block">{t.nav.portalSub}</span>}
      </span>
    </Link>
  );
}

export function LanguageSwitch({ dark = false }: { dark?: boolean }) {
  const { lang, setLang } = useLanguage();
  const { user, setUser } = useAuth();

  function choose(next: Lang) {
    if (next === lang) return;
    setLang(next);
    if (user) {
      me.update({ preferred_language: next }).then(setUser).catch(() => undefined);
    }
  }

  return (
    <div role="group" aria-label="Language"
      className={cx("inline-flex items-center rounded border p-0.5 text-xs font-semibold",
        dark ? "border-white/25 bg-white/10" : "border-line bg-paper")}>
      {([["en", "EN"], ["hi", "हिन्दी"]] as const).map(([code, label]) => (
        <button key={code} type="button" onClick={() => choose(code)} aria-pressed={lang === code}
          className={cx("rounded-[4px] px-2 py-0.5 transition-colors",
            lang === code
              ? (dark ? "bg-white text-ink" : "bg-ink text-white")
              : (dark ? "text-white/80 hover:text-white" : "text-muted hover:text-ink"))}>
          {label}
        </button>
      ))}
    </div>
  );
}

const navLink = ({ isActive }: { isActive: boolean }) =>
  cx("border-b-2 px-3 py-2 text-[0.95rem] font-semibold transition-colors",
    isActive ? "border-ink text-ink" : "border-transparent text-muted hover:text-ink");

export function Disclaimer() {
  const { user } = useAuth();
  const { t } = useLanguage();
  return (
    <footer className="mt-16 border-t-4 border-ink bg-surface">
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-8 text-sm sm:px-6 md:grid-cols-[1.5fr_1fr_1fr]">
        <div className="space-y-2">
          <h2 className="text-base font-bold text-ink">{t.footer.aboutTitle}</h2>
          <p className="text-muted leading-relaxed">{t.footer.guidance}</p>
        </div>
        <div className="space-y-2">
          <h2 className="text-base font-bold text-ink">{t.footer.linksTitle}</h2>
          <ul className="space-y-1.5 text-muted">
            {user && <li><Link to="/dashboard" className="hover:text-ink hover:underline">{t.nav.dashboard}</Link></li>}
            <li><Link to="/schemes" className="hover:text-ink hover:underline">{t.nav.schemes}</Link></li>
            {user && <li><Link to="/saved" className="hover:text-ink hover:underline">{t.nav.saved}</Link></li>}
            {user && <li><Link to="/assistant" className="hover:text-ink hover:underline">{t.nav.ask}</Link></li>}
            <li><Link to="/privacy" className="hover:text-ink hover:underline">{t.footer.privacyLink}</Link></li>
          </ul>
        </div>
        <div className="space-y-2">
          <h2 className="text-base font-bold text-ink">{t.footer.safetyTitle}</h2>
          <p className="border-l-2 border-accent pl-3 text-muted">{t.footer.noSensitive}</p>
          <p className="pt-1 text-xs text-muted">
            <Link to="/privacy" className="font-semibold text-ink underline">{t.footer.privacyLink}</Link>
          </p>
        </div>
      </div>
    </footer>
  );
}

export function CitizenShell() {
  const { user, logout } = useAuth();
  const { t } = useLanguage();
  const nav = useNavigate();
  const [open, setOpen] = useState(false);
  const links = user
    ? [["/dashboard", t.nav.dashboard], ["/schemes", t.nav.schemes], ["/saved", t.nav.saved], ["/assistant", t.nav.ask]]
    : [["/schemes", t.nav.browseSchemes]];
  const staff = user && (user.role === "ADMIN" || user.role === "CONTENT_MANAGER");

  return (
    <div className="flex min-h-dvh flex-col">
      {/* Top civic tricolor accent & utility strip */}
      <div className="grid h-1 grid-cols-3" aria-hidden>
        <div className="bg-[#FF671F]" />
        <div className="bg-white" />
        <div className="bg-[#046A38]" />
      </div>
      <div className="border-b border-line bg-[#EEF2F7] text-xs text-text">
        <div className="mx-auto flex min-h-9 max-w-6xl items-center justify-between gap-3 px-4 py-1 sm:px-6">
          <span className="truncate font-semibold text-ink">{t.nav.govBanner}</span>
          <div className="flex shrink-0 items-center gap-3">
            <a href="#main" className="hidden text-muted hover:text-ink hover:underline sm:inline">{t.nav.skipToContent}</a>
            <LanguageSwitch />
          </div>
        </div>
      </div>

      <header className="sticky top-0 z-30 border-b border-line bg-surface">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
          <Logo />
          <nav aria-label="Main" className="hidden items-center gap-1 md:flex">
            {links.map(([to, label]) => <NavLink key={to} to={to} className={navLink}>{label}</NavLink>)}
            {staff && <NavLink to="/admin" className={navLink}>{t.nav.admin}</NavLink>}
          </nav>
          <div className="hidden items-center gap-2 md:flex">
            {user ? (
              <>
                <NavLink to="/settings" className={navLink}>{user.display_name.split(" ")[0]}</NavLink>
                <button className="rounded-control border border-line px-3 py-1.5 text-sm font-semibold text-ink hover:border-ink/40"
                  onClick={async () => { await logout(); nav("/"); }}>{t.nav.signOut}</button>
              </>
            ) : (
              <>
                <NavLink to="/login" className={navLink}>{t.nav.signIn}</NavLink>
                <Link to="/register" className="rounded-control bg-ink px-4 py-2 text-sm font-semibold text-white hover:bg-ink-soft">{t.nav.createAccount}</Link>
              </>
            )}
          </div>
          <button className="rounded-control p-2 md:hidden" aria-expanded={open} aria-controls="mobile-nav" aria-label={t.nav.menu} onClick={() => setOpen(!open)}>
            <svg viewBox="0 0 24 24" className="size-6" aria-hidden><path d={open ? "M6 6l12 12M18 6L6 18" : "M4 7h16M4 12h16M4 17h16"} stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>
          </button>
        </div>
        {open && (
          <nav id="mobile-nav" aria-label="Mobile" className="flex flex-col gap-1 border-t border-line px-4 py-3 md:hidden" onClick={() => setOpen(false)}>
            {links.map(([to, label]) => <NavLink key={to} to={to} className={navLink}>{label}</NavLink>)}
            {staff && <NavLink to="/admin" className={navLink}>{t.nav.admin}</NavLink>}
            {user ? (
              <>
                <NavLink to="/settings" className={navLink}>{t.nav.accountSettings}</NavLink>
                <button className="rounded-control px-3 py-2 text-left font-semibold text-muted" onClick={async () => { await logout(); nav("/"); }}>{t.nav.signOut}</button>
              </>
            ) : (
              <>
                <NavLink to="/login" className={navLink}>{t.nav.signIn}</NavLink>
                <NavLink to="/register" className={navLink}>{t.nav.createAccount}</NavLink>
              </>
            )}
          </nav>
        )}
      </header>
      <main id="main" className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6">
        <Outlet />
      </main>
      <Disclaimer />
    </div>
  );
}

export function RequireAuth({ children, roles }: { children: ReactNode; roles?: string[] }) {
  const { user, ready } = useAuth();
  const loc = useLocation();
  if (!ready) return <div className="mx-auto max-w-6xl px-6"><PageLoading /></div>;
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname + loc.search }} />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/dashboard" replace />;
  return <>{children}</>;
}

export function GuestOnly({ children }: { children: ReactNode }) {
  const { user, ready } = useAuth();
  if (!ready) return null;
  if (user) return <Navigate to="/dashboard" replace />;
  return <>{children}</>;
}

const adminLinks: [string, string, boolean?][] = [
  ["/admin", "Overview", true], ["/admin/schemes", "Schemes"], ["/admin/documents", "Documents"],
  ["/admin/policy-changes", "Policy changes"], ["/admin/rules", "Rule reviews"], ["/admin/audit", "Audit log"],
  ["/admin/users", "Users"],
];

export function AdminShell() {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  const items = adminLinks.filter(([to]) => user?.role === "ADMIN" || !["/admin/audit", "/admin/users"].includes(to));
  return (
    <div className="flex min-h-dvh flex-col md:flex-row">
      <aside className="bg-ink text-white md:sticky md:top-0 md:h-dvh md:w-60 md:shrink-0">
        <div className="flex items-center justify-between px-5 py-5"><Logo light /></div>
        <p className="px-5 pb-3 text-sm text-white/60">Administration</p>
        <nav aria-label="Admin" className="flex gap-1 overflow-x-auto px-3 pb-3 md:flex-col md:overflow-visible">
          {items.map(([to, label, end]) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) =>
              cx("whitespace-nowrap rounded-control px-3 py-2 font-medium", isActive ? "bg-white/15 text-white" : "text-white/75 hover:bg-white/10 hover:text-white")}>
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="hidden px-5 py-4 text-sm text-white/70 md:absolute md:bottom-0 md:block">
          <p className="truncate">{user?.email}</p>
          <div className="mt-2 flex gap-3">
            <Link to="/dashboard" className="underline">Citizen view</Link>
            <button className="underline" onClick={async () => { await logout(); nav("/"); }}>Sign out</button>
          </div>
        </div>
      </aside>
      <main id="main" className="min-w-0 flex-1 px-4 py-8 sm:px-8"><Outlet /></main>
    </div>
  );
}
