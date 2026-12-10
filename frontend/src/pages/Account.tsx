import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Button, Dl, ErrorNote, Field, PageHeader, Section, useToast } from "../components/ui";
import { api } from "../lib/api";
import { date } from "../lib/format";
import { useSession } from "../lib/session";

export default function Account() {
  const { user, signOut } = useSession();
  const navigate = useNavigate();
  const toast = useToast();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  if (!user) return null;

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (next !== confirm) return setError("The new passwords don't match.");
    setBusy(true);
    setError(null);
    try {
      await api("/api/auth/password", { method: "POST", json: { current_password: current, new_password: next } });
      toast("Password changed");
      setCurrent(""); setNext(""); setConfirm("");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid gap-20">
      <PageHeader title="Account" />
      <Section n={1} title="Profile">
        <Dl rows={[["Name", user.name], ["Email", user.email], ["Role", user.role === "admin" ? "Administrator" : "Credit officer"], ["Member since", date(user.created_at)]]} />
      </Section>
      <Section n={2} title="Change password">
        <form onSubmit={submit} className="grid gap-4">
          <Field label="Current password">{(id) => <input id={id} className="input" type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} />}</Field>
          <Field label="New password" hint="At least 10 characters.">{(id, d) => <input id={id} aria-describedby={d} className="input" type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} />}</Field>
          <Field label="Confirm new password">{(id) => <input id={id} className="input" type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />}</Field>
          {error && <ErrorNote>{error}</ErrorNote>}
          <div><Button type="submit" busy={busy} disabled={!current || next.length < 10 || !confirm}>Change password</Button></div>
        </form>
      </Section>
      <Section n={3} title="Session">
        <Button variant="secondary" onClick={async () => { await signOut(); navigate("/signin"); }}>Sign out</Button>
      </Section>
    </div>
  );
}
