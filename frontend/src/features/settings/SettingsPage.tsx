import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { useAuth, useLanguage, useToast } from "@/app/providers";
import { Button, Card, ErrorState, Input, LinkButton, Notice, PageHeader } from "@/components/ui";
import { useAction, useAsync } from "@/hooks/useAsync";
import { fmt, type Lang } from "@/i18n";
import { me } from "@/services/endpoints";
import { cx, formatDate } from "@/utils/format";

export function SettingsPage() {
  const { user, setUser, logout } = useAuth();
  const { lang, setLang, t } = useLanguage();
  const toast = useToast();
  const nav = useNavigate();
  const profile = useAsync(() => me.profile(), []);
  const [name, setName] = useState(user?.display_name ?? "");
  const [pw, setPw] = useState({ current: "", next: "", confirm: "" });
  const [pwLocal, setPwLocal] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const rename = useAction((n: string) => me.update({ display_name: n }));
  const saveLang = useAction((l: Lang) => me.update({ preferred_language: l }));
  const changePw = useAction(async (c: string, n: string) => { await me.changePassword(c, n); return true; });
  const withdraw = useAction(async () => { await me.withdrawConsent(); return true; });
  const del = useAction(me.requestDeletion);
  const consent = profile.data?.profile?.consent_for_matching;

  async function chooseLang(next: Lang) {
    if (next === lang) return;
    setLang(next);
    const u = await saveLang.run(next);
    if (u) {
      setUser(u);
      toast(next === "hi" ? "भाषा अपडेट हो गई।" : "Language updated.");
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <PageHeader title={t.settings.title} description={fmt(t.settings.signedInAs, { email: user?.email ?? "" })} />

      <Card>
        <h2 className="text-lg">{t.settings.languageTitle}</h2>
        <p className="mt-1 text-sm text-muted">{t.settings.languageDesc}</p>
        <div role="group" aria-label={t.settings.languageTitle} className="mt-3 grid max-w-sm grid-cols-2 gap-2">
          {([["en", "English"], ["hi", "हिन्दी"]] as const).map(([code, label]) => (
            <button key={code} type="button" disabled={saveLang.pending} onClick={() => chooseLang(code)} aria-pressed={lang === code}
              className={cx("h-11 rounded-control border font-semibold transition-colors",
                lang === code ? "border-ink bg-ink text-white" : "border-line bg-surface text-ink hover:border-ink/40")}>
              {label}
            </button>
          ))}
        </div>
        {saveLang.error && <div className="mt-3"><ErrorState message={saveLang.error.message} /></div>}
      </Card>

      <Card>
        <h2 className="text-lg">{t.settings.yourNameTitle}</h2>
        <form className="mt-3 flex flex-wrap items-end gap-3" onSubmit={async (e) => {
          e.preventDefault();
          const u = await rename.run(name);
          if (u) { setUser(u); toast(t.settings.nameUpdated); }
        }}>
          <div className="min-w-60 flex-1"><Input label={t.settings.displayName} value={name} onChange={(e) => setName(e.target.value)} error={rename.error?.fieldErrors().display_name} /></div>
          <Button type="submit" loading={rename.pending} disabled={name.trim().length < 2 || name === user?.display_name}>{t.settings.updateName}</Button>
        </form>
      </Card>

      <Card>
        <h2 className="text-lg">{t.settings.changePwTitle}</h2>
        <form className="mt-3 space-y-4" onSubmit={async (e) => {
          e.preventDefault();
          if (pw.next !== pw.confirm) { setPwLocal(t.settings.pwMismatch); return; }
          setPwLocal(null);
          if (await changePw.run(pw.current, pw.next)) {
            // The server signs out every session after a password change.
            toast(t.settings.pwChanged);
            await logout().catch(() => undefined);
            nav("/login");
          }
        }}>
          {(pwLocal || changePw.error) && <ErrorState message={pwLocal ?? changePw.error!.message} />}
          <Input label={t.settings.currentPw} type="password" autoComplete="current-password" value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} />
          <Input label={t.settings.newPw} type="password" autoComplete="new-password" hint={t.auth.passwordHint}
            value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} error={changePw.error?.fieldErrors().new_password} />
          <Input label={t.settings.confirmNewPw} type="password" autoComplete="new-password" value={pw.confirm} onChange={(e) => setPw({ ...pw, confirm: e.target.value })} />
          <Button type="submit" loading={changePw.pending} disabled={!pw.current || !pw.next}>{t.settings.changePwBtn}</Button>
        </form>
      </Card>

      <Card>
        <h2 className="text-lg">{t.settings.profileConsentTitle}</h2>
        {profile.data?.profile ? (
          <div className="mt-2 space-y-3">
            <p className="text-muted">
              {fmt(t.settings.profileSummary, { v: profile.data.profile.profile_version ?? 1, date: formatDate(profile.data.profile.updated_at, true, lang) })}{" "}
              {consent ? fmt(t.settings.consentGiven, { date: formatDate(profile.data.profile.consent_at, false, lang) }) : t.settings.consentOff}
            </p>
            <div className="flex flex-wrap gap-2">
              <LinkButton to="/profile" variant="secondary">{t.dashboard.editProfile}</LinkButton>
              {consent && <Button variant="secondary" loading={withdraw.pending} onClick={async () => {
                if (await withdraw.run()) { toast(t.settings.consentWithdrawnToast); profile.reload(); }
              }}>{t.settings.withdrawConsent}</Button>}
            </div>
            {withdraw.error && <ErrorState message={withdraw.error.message} />}
          </div>
        ) : <p className="mt-2 text-muted">{t.settings.noProfileYet}</p>}
      </Card>

      <Card className="border-danger/30">
        <h2 className="text-lg">{t.settings.deleteTitle}</h2>
        <p className="mt-1 text-muted">{t.settings.deleteDesc}</p>
        {del.error && <div className="mt-3"><ErrorState message={del.error.message} /></div>}
        {!confirmDelete ? (
          <Button variant="secondary" className="mt-3" onClick={() => setConfirmDelete(true)}>{t.settings.deleteBtn}</Button>
        ) : (
          <div className="mt-3 space-y-3">
            <Notice tone="danger">{t.settings.deleteConfirm}</Notice>
            <div className="flex gap-2">
              <Button variant="danger" loading={del.pending} onClick={async () => {
                const r = await del.run();
                if (r) { await logout().catch(() => undefined); nav("/"); }
              }}>{t.settings.deleteYes}</Button>
              <Button variant="ghost" onClick={() => setConfirmDelete(false)}>{t.settings.cancel}</Button>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
