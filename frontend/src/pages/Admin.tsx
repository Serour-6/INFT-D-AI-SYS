import { useState, type FormEvent } from "react";
import { Button, ErrorNote, Field, Loading, PageHeader, Pager, Section, useToast } from "../components/ui";
import { api } from "../lib/api";
import { date, relative } from "../lib/format";
import { useLoad, useSession } from "../lib/session";
import type { Role, User } from "../lib/types";

interface AuditEntry { id: number; action: string; target: string | null; detail: string | null; created_at: string; user_name: string | null; user_email: string | null }

const ACTION_LABEL: Record<string, string> = {
  signed_in: "Signed in", sign_in_failed: "Failed sign-in", scored: "Scored", decided: "Decided", decision_changed: "Changed a decision",
  batch_scored: "Scored a batch", exported: "Exported CSV", user_created: "Added a user", user_updated: "Updated a user",
  password_changed: "Changed password", demo_data_seeded: "Loaded demo data",
};

export default function Admin() {
  return (
    <div className="grid gap-20">
      <PageHeader title="Team and audit" wide>Manage who can sign in, and see every action taken in the system.</PageHeader>
      <Team />
      <Audit />
    </div>
  );
}

function Team() {
  const { user: me } = useSession();
  const toast = useToast();
  const { data, error, reload } = useLoad<{ items: User[] }>("/api/users");
  const [form, setForm] = useState({ name: "", email: "", role: "officer" as Role, password: "" });
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [resetFor, setResetFor] = useState<number | null>(null);
  const [resetPw, setResetPw] = useState("");

  async function add(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setFormError(null);
    try {
      await api("/api/users", { method: "POST", json: form });
      toast(`Added ${form.name}`);
      setForm({ name: "", email: "", role: "officer", password: "" });
      reload();
    } catch (err) {
      setFormError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function patch(u: User, body: Partial<{ role: Role; active: boolean; password: string }>, message: string) {
    try {
      await api(`/api/users/${u.id}`, { method: "PATCH", json: body });
      toast(message);
      reload();
      return true;
    } catch (err) {
      toast((err as Error).message, "error");
      return false;
    }
  }

  return (
    <Section n={1} title="Team" wide>
      {error && <ErrorNote>{error}</ErrorNote>}
      {!data && !error && <Loading />}
      {data && (
        <ul className="grid gap-1">
          {data.items.map((u) => (
            <li key={u.id} className="-mx-3 rounded-xl px-3 py-3 hover:bg-[#f7f7f4]">
              <div className="grid items-center gap-3 sm:grid-cols-[minmax(0,1fr)_auto_auto_auto]">
                <div className="min-w-0">
                  <p className="font-medium text-heading">{u.name}{u.id === me?.id && <span className="ml-2 text-[12px] font-normal text-muted">You</span>}{!u.active && <span className="ml-2 rounded-full bg-[#f6e9e5] px-2 py-0.5 text-[11px] text-high">Deactivated</span>}</p>
                  <p className="truncate text-[13px] text-muted">{u.email} · {u.last_login_at ? `last signed in ${relative(u.last_login_at)}` : "never signed in"}</p>
                </div>
                <select className="input h-8 w-[130px] text-[13px]" aria-label={`Role for ${u.name}`} value={u.role} disabled={u.id === me?.id}
                  onChange={(e) => patch(u, { role: e.target.value as Role }, `${u.name} is now ${e.target.value === "admin" ? "an administrator" : "an officer"}`)}>
                  <option value="officer">Officer</option>
                  <option value="admin">Administrator</option>
                </select>
                <Button variant="ghost" className="h-8 text-[13px]" onClick={() => { setResetFor(resetFor === u.id ? null : u.id); setResetPw(""); }}>Reset password</Button>
                <Button variant={u.active ? "danger" : "secondary"} className="h-8 px-3.5 text-[13px]" disabled={u.id === me?.id}
                  onClick={() => patch(u, { active: !u.active }, u.active ? `Deactivated ${u.name}` : `Reactivated ${u.name}`)}>
                  {u.active ? "Deactivate" : "Reactivate"}
                </Button>
              </div>
              {resetFor === u.id && (
                <form className="mt-3 flex flex-wrap items-end gap-2" onSubmit={async (e) => { e.preventDefault(); if (await patch(u, { password: resetPw }, `Reset ${u.name}'s password`)) setResetFor(null); }}>
                  <Field label="New password" hint="At least 10 characters. Signs them out everywhere." className="min-w-[240px] flex-1">
                    {(id, d) => <input id={id} aria-describedby={d} className="input" type="password" autoComplete="new-password" value={resetPw} onChange={(e) => setResetPw(e.target.value)} />}
                  </Field>
                  <Button type="submit" className="mb-6" disabled={resetPw.length < 10}>Set password</Button>
                </form>
              )}
            </li>
          ))}
        </ul>
      )}

      <form onSubmit={add} className="mt-10 grid gap-4 rounded-2xl border border-line p-5 sm:grid-cols-2">
        <p className="font-medium text-heading sm:col-span-2">Add a team member</p>
        <Field label="Name">{(id) => <input id={id} className="input" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />}</Field>
        <Field label="Work email">{(id) => <input id={id} className="input" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />}</Field>
        <Field label="Role">
          {(id) => (
            <select id={id} className="input" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}>
              <option value="officer">Credit officer</option>
              <option value="admin">Administrator</option>
            </select>
          )}
        </Field>
        <Field label="Temporary password" hint="At least 10 characters. Share it privately.">
          {(id, d) => <input id={id} aria-describedby={d} className="input" type="password" autoComplete="new-password" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />}
        </Field>
        {formError && <div className="sm:col-span-2"><ErrorNote>{formError}</ErrorNote></div>}
        <div className="sm:col-span-2"><Button type="submit" busy={busy} disabled={!form.name || !form.email || form.password.length < 10}>Add team member</Button></div>
      </form>
    </Section>
  );
}

function Audit() {
  const [offset, setOffset] = useState(0);
  const [action, setAction] = useState("");
  const q = new URLSearchParams({ limit: "25", offset: String(offset) });
  if (action) q.set("action", action);
  const { data, error } = useLoad<{ total: number; actions: string[]; items: AuditEntry[] }>(`/api/audit?${q}`);

  return (
    <Section n={2} title="Audit trail" wide aside={
      data && (
        <select className="input h-8 w-[180px] text-[13px]" aria-label="Filter by action" value={action} onChange={(e) => { setAction(e.target.value); setOffset(0); }}>
          <option value="">All actions</option>
          {data.actions.map((a) => <option key={a} value={a}>{ACTION_LABEL[a] ?? a}</option>)}
        </select>
      )
    }>
      {error && <ErrorNote>{error}</ErrorNote>}
      {!data && !error && <Loading />}
      {data && (
        <>
          <ol className="grid gap-3">
            {data.items.map((e) => (
              <li key={e.id} className="grid grid-cols-[120px_minmax(0,1fr)] gap-[18px] sm:gap-[35px]">
                <time className="text-muted tabular-nums" dateTime={e.created_at} title={date(e.created_at, true)}>{relative(e.created_at)}</time>
                <div className="min-w-0">
                  <p className="text-heading">
                    <span className="font-medium">{e.user_name ?? "System"}</span>{" "}
                    {(ACTION_LABEL[e.action] ?? e.action).toLowerCase()}{e.target ? <span className="text-muted"> {e.target}</span> : null}
                  </p>
                  {e.detail && <p className="truncate text-[13px] text-muted">{e.detail}</p>}
                </div>
              </li>
            ))}
          </ol>
          <Pager total={data.total} limit={25} offset={offset} onChange={setOffset} />
        </>
      )}
    </Section>
  );
}
