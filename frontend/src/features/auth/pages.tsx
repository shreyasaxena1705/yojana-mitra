import { useState, type ChangeEvent, type FormEvent, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";

import { useAuth, useLanguage } from "@/app/providers";
import { Button, Card, ErrorState, Input, LinkButton, Notice, Stamp } from "@/components/ui";
import { useAction } from "@/hooks/useAsync";
import type { Lang } from "@/i18n";
import { auth } from "@/services/endpoints";
import { cx } from "@/utils/format";

/* ---------------- Landing ---------------- */
export function LandingPage() {
  const { user } = useAuth();
  const { t } = useLanguage();
  return (
    <div className="space-y-20">
      <section className="grid items-start gap-12 pt-2 lg:grid-cols-[1fr_1.05fr]">
        <div className="lg:pt-6">
          <h1 className="text-4xl leading-[1.12] tracking-tight sm:text-[3.2rem]">
            {t.landing.heroTitle}
          </h1>
          <p className="mt-6 max-w-[34rem] text-lg text-muted">
            {t.landing.heroDesc}
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-x-5 gap-y-3">
            {user ? <LinkButton to="/dashboard" size="lg">{t.landing.ctaDashboard}</LinkButton> : (
              <>
                <LinkButton to="/register" size="lg">{t.landing.ctaCheck}</LinkButton>
                <Link to="/schemes" className="font-semibold text-ink underline underline-offset-4">{t.landing.ctaBrowse}</Link>
              </>
            )}
          </div>
        </div>

        {/* A page from a register: the result explained row by row, with the page of the rule book each line came from. */}
        <figure aria-label={t.landing.exampleAria} className="relative">
          <div className="ruled overflow-hidden rounded-[4px] border border-[#D5DCE7] shadow-[4px_6px_0_#E4E8EF]">
            <div className="flex h-12 items-center justify-between pl-14 pr-4">
              <span className="font-bold text-ink">{t.landing.exampleTitle} <span className="font-normal text-muted">{t.landing.exampleTag}</span></span>
              <span className="text-sm text-muted">{t.landing.examplePage}</span>
            </div>
            <ul>
              {t.landing.rows.map((r, i) => (
                <li key={r.id} className="grid h-12 grid-cols-[2.75rem_1fr_auto] items-center pr-4">
                  <span className="flex justify-center"><Stamp outcome={r.outcome} seed={r.id} delay={250 + i * 160} /></span>
                  <span className="truncate pl-3">{r.text}</span>
                  <span className={r.outcome === "UNKNOWN" ? "text-sm font-semibold text-info" : "text-sm text-muted"}>{r.note}</span>
                </li>
              ))}
              <li className="flex h-12 items-center pl-14 pr-4 text-sm font-semibold text-nomatch">{t.landing.exampleResult}</li>
              <li className="h-12" aria-hidden />
            </ul>
          </div>
          <figcaption className="mt-3 text-sm text-muted">
            {t.landing.exampleCaption}
          </figcaption>
        </figure>
      </section>

      <section aria-labelledby="asks" className="grid gap-10 border-t border-line pt-12 lg:grid-cols-[18rem_1fr]">
        <div>
          <h2 id="asks" className="text-2xl">{t.landing.asksTitle}</h2>
          <p className="mt-2 text-muted">{t.landing.asksSub}</p>
        </div>
        <dl className="grid gap-x-10 gap-y-6 sm:grid-cols-2">
          {t.landing.asks.map(([title, desc]) => (
            <div key={title}>
              <dt className="font-bold text-ink">{title}</dt>
              <dd className="mt-1 text-muted">{desc}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section aria-labelledby="never" className="grid gap-10 lg:grid-cols-[18rem_1fr]">
        <h2 id="never" className="text-2xl">{t.landing.neverTitle}</h2>
        <div className="max-w-2xl space-y-3 border-l-4 border-accent pl-5">
          <p>{t.landing.neverBody}</p>
          <p className="text-muted">{t.landing.neverGuidance}
            {" "}<Link to="/privacy" className="font-semibold text-ink underline">{t.footer.privacyLink}</Link></p>
        </div>
      </section>
    </div>
  );
}

/* ---------------- Auth forms ---------------- */
function AuthFrame({ title, children, footer }: { title: string; children: ReactNode; footer: ReactNode }) {
  return (
    <div className="mx-auto max-w-md py-6">
      <h1 className="text-3xl tracking-tight">{title}</h1>
      <Card className="mt-6">{children}</Card>
      <p className="mt-4 text-center text-muted">{footer}</p>
    </div>
  );
}

export function LoginPage() {
  const { login } = useAuth();
  const { t } = useLanguage();
  const nav = useNavigate();
  const loc = useLocation() as { state?: { from?: string } };
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const action = useAction(login);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const user = await action.run(email, password);
    if (user) nav(loc.state?.from ?? (user.role === "CITIZEN" ? "/dashboard" : "/admin"), { replace: true });
  }
  return (
    <AuthFrame title={t.auth.signInTitle} footer={<>{t.auth.newHere} <Link className="font-semibold text-ink underline" to="/register">{t.auth.createAccountLink}</Link></>}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        {action.error && <ErrorState message={action.error.message} />}
        <Input label={t.auth.email} type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        <Input label={t.auth.password} type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        <Button type="submit" className="w-full" loading={action.pending} disabled={!email || !password}>{t.auth.signInTitle}</Button>
        <Link to="/forgot-password" className="block text-center text-sm text-muted underline">{t.auth.forgotLink}</Link>
      </form>
    </AuthFrame>
  );
}

export function RegisterPage() {
  const { register } = useAuth();
  const { lang, setLang, t } = useLanguage();
  const nav = useNavigate();
  const [f, setF] = useState({ name: "", email: "", password: "", confirm: "" });
  const [preferredLang, setPreferredLang] = useState<Lang>(lang);
  const [local, setLocal] = useState<Record<string, string>>({});
  const action = useAction(register);
  const server = action.error?.fieldErrors() ?? {};
  const err = (k: string, serverKey = k) => local[k] ?? server[serverKey];

  function chooseLanguage(next: Lang) {
    setPreferredLang(next);
    setLang(next);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    const v: Record<string, string> = {};
    if (f.name.trim().length < 2) v.name = t.auth.errName;
    if (!/^\S+@\S+\.\S+$/.test(f.email)) v.email = t.auth.errEmail;
    if (f.password.length < 8 || !/\d/.test(f.password) || !/[a-z]/i.test(f.password))
      v.password = t.auth.errPassword;
    if (f.password !== f.confirm) v.confirm = t.auth.errConfirm;
    setLocal(v);
    if (Object.keys(v).length) return;
    const user = await action.run(f.name, f.email, f.password, f.confirm, preferredLang);
    if (user) nav("/profile/setup", { replace: true });
  }
  const set = (k: keyof typeof f) => (e: ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });
  return (
    <AuthFrame title={t.auth.createTitle} footer={<>{t.auth.alreadyRegistered} <Link className="font-semibold text-ink underline" to="/login">{t.auth.signInLink}</Link></>}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        {action.error && !action.error.details.length && <ErrorState message={action.error.message} />}
        <div className="flex flex-col gap-1.5">
          <span className="text-sm font-semibold text-text">{t.auth.preferredLanguage}</span>
          <div role="group" aria-label={t.auth.preferredLanguage} className="grid grid-cols-2 gap-2">
            {([["en", "English"], ["hi", "हिन्दी"]] as const).map(([code, label]) => (
              <button key={code} type="button" onClick={() => chooseLanguage(code)} aria-pressed={preferredLang === code}
                className={cx("h-11 rounded-control border font-semibold transition-colors",
                  preferredLang === code ? "border-ink bg-ink text-white" : "border-line bg-surface text-ink hover:border-ink/40")}>
                {label}
              </button>
            ))}
          </div>
          <p className="text-sm text-muted">{t.auth.preferredLanguageHint}</p>
        </div>
        <Input label={t.auth.fullName} autoComplete="name" value={f.name} onChange={set("name")} error={err("name")} required />
        <Input label={t.auth.email} type="email" autoComplete="email" value={f.email} onChange={set("email")} error={err("email")} required />
        <Input label={t.auth.password} type="password" autoComplete="new-password" value={f.password} onChange={set("password")}
          error={err("password")} hint={t.auth.passwordHint} required />
        <Input label={t.auth.confirmPassword} type="password" autoComplete="new-password" value={f.confirm} onChange={set("confirm")}
          error={err("confirm", "request")} required />
        <Button type="submit" className="w-full" loading={action.pending}>{t.auth.createSubmit}</Button>
      </form>
    </AuthFrame>
  );
}

export function ForgotPasswordPage() {
  const { t } = useLanguage();
  const [email, setEmail] = useState("");
  const action = useAction(auth.forgot);
  const [msg, setMsg] = useState<string | null>(null);
  return (
    <AuthFrame title={t.auth.forgotTitle} footer={<Link className="underline" to="/login">{t.auth.backToSignIn}</Link>}>
      {msg ? <Notice>{msg}</Notice> : (
        <form className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const r = await action.run(email); if (r) setMsg(r.message); }}>
          {action.error && <ErrorState message={action.error.message} />}
          <Input label={t.auth.email} type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          <Button type="submit" className="w-full" loading={action.pending} disabled={!email}>{t.auth.requestReset}</Button>
        </form>
      )}
    </AuthFrame>
  );
}

export function PrivacyPage() {
  const { t } = useLanguage();
  return (
    <article className="mx-auto max-w-2xl space-y-4">
      <h1 className="text-3xl">{t.privacy.title}</h1>
      <p>{t.privacy.intro}</p>
      <h2 className="pt-2 text-xl">{t.privacy.collectTitle}</h2>
      <p>{t.privacy.collectBody}</p>
      <h2 className="pt-2 text-xl">{t.privacy.neverTitle}</h2>
      <p>{t.privacy.neverBody}</p>
      <h2 className="pt-2 text-xl">{t.privacy.seeTitle}</h2>
      <p>{t.privacy.seeBody}</p>
      <h2 className="pt-2 text-xl">{t.privacy.choicesTitle}</h2>
      <p>{t.privacy.choicesBody}</p>
      <h2 className="pt-2 text-xl">{t.privacy.guidanceTitle}</h2>
      <p>{t.privacy.guidanceBody}</p>
    </article>
  );
}

export function NotFoundPage() {
  const { t } = useLanguage();
  return (
    <div className="py-16 text-center">
      <h1 className="text-3xl">{t.auth.notFoundTitle}</h1>
      <p className="mt-2 text-muted">{t.auth.notFoundDesc}</p>
      <LinkButton to="/" className="mt-6">{t.auth.goHome}</LinkButton>
    </div>
  );
}
