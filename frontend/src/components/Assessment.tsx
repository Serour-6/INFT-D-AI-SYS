import { ArrowDownRight, ArrowUpRight } from "lucide-react";
import { useState, type FormEvent } from "react";
import { api } from "../lib/api";
import { date, decisionVerb, featureLabel, featureValue, pct, statusLabel } from "../lib/format";
import { useSession } from "../lib/session";
import type { Application, Decision } from "../lib/types";
import { RiskOrb } from "./Orb";
import { BandBadge, Button, Field, Segmented, StatusBadge, useToast } from "./ui";

const bandSentence = {
  low: "Below the 20% line. Standard review applies.",
  medium: "Between the 20% and 40% lines. Look closely at the drivers below.",
  high: "Above the 40% line. Check the drivers and consider referring.",
};

/** The orb, the number and the three strongest drivers. */
export function ScoreResult({ app }: { app: Application }) {
  return (
    <div>
      <div className="flex flex-col items-center gap-8 sm:flex-row sm:items-center">
        <RiskOrb probability={app.default_probability} band={app.risk_band} size={176} />
        <div className="text-center sm:text-left">
          <p className="text-[13px] text-muted">Estimated default probability</p>
          <p className="text-[44px] leading-[52px] font-medium tracking-[-0.03em] text-heading tabular-nums">{pct(app.default_probability)}</p>
          <div className="mt-1"><BandBadge band={app.risk_band} /></div>
          <p className="mt-2 max-w-[260px] text-[13px] leading-5 text-muted">{bandSentence[app.risk_band]}</p>
        </div>
      </div>
      <div className="mt-10">
        <p className="mb-3 text-[13px] text-muted">What moved the estimate most, compared with a typical training application</p>
        <ul className="grid gap-2">
          {app.reasons.map((r) => {
            const up = r.direction === "raises risk";
            return (
              <li key={r.feature} className="flex items-center justify-between gap-4 rounded-xl bg-[#f7f7f4] px-4 py-3">
                <span>
                  <span className="block font-medium text-heading">{featureLabel[r.feature]}</span>
                  <span className="block text-[13px] text-muted">{featureValue(r.feature, app[r.feature])}</span>
                </span>
                <span className={`inline-flex items-center gap-1 text-[13px] font-medium ${up ? "text-high" : "text-low"}`}>
                  {up ? <ArrowUpRight className="size-4" /> : <ArrowDownRight className="size-4" />}
                  {up ? "Raises risk" : "Lowers risk"}
                </span>
              </li>
            );
          })}
        </ul>
        <p className="mt-3 text-[12px] leading-5 text-muted">
          These are linear contributions from the model, not causes. They aren't adverse-action reasons. Model {app.model_version}.
        </p>
      </div>
    </div>
  );
}

/** Human decision form plus the decision history. The model never decides. */
export function DecisionPanel({ app, onDecided }: { app: Application; onDecided: (a: Application) => void }) {
  const { user } = useSession();
  const toast = useToast();
  const final = app.status === "approved" || app.status === "declined";
  const canDecide = !final || user?.role === "admin";
  const [decision, setDecision] = useState<Decision>(app.risk_band === "high" ? "referred" : "approved");
  const [rationale, setRationale] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(!final);
  const tooShort = rationale.trim().length < 15;

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (tooShort) return setError("Write at least 15 characters so the next reviewer understands your reasoning.");
    setBusy(true);
    setError(null);
    try {
      const updated = await api<Application>(`/api/applications/${app.id}/decision`, { method: "POST", json: { decision, rationale } });
      toast(`${app.reference} ${statusLabel[updated.status].toLowerCase()}`);
      setRationale("");
      setEditing(false);
      onDecided(updated);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid gap-8">
      <div className="flex items-center justify-between gap-4">
        <span className="text-muted">Current status</span>
        <StatusBadge status={app.status} />
      </div>

      {editing && canDecide ? (
        <form onSubmit={submit} className="grid gap-5 rounded-2xl border border-line p-5">
          {final && <p className="text-[13px] text-muted">You're changing a final decision. The earlier decision stays in the history.</p>}
          <div className="grid gap-2">
            <span className="text-[13px] font-medium text-heading">Your decision</span>
            <Segmented
              label="Decision"
              value={decision}
              onChange={setDecision}
              options={(["approved", "declined", "referred"] as Decision[]).map((d) => ({ value: d, label: decisionVerb[d] }))}
            />
          </div>
          <Field label="Reasoning" hint="Recorded with your name in the audit trail. Don't include personal information." error={error}>
            {(id, d) => (
              <textarea
                id={id}
                aria-describedby={d}
                aria-invalid={!!error}
                rows={3}
                maxLength={1000}
                className="input"
                placeholder={decision === "referred" ? "What should the senior reviewer check?" : "What did you weigh beyond the model's estimate?"}
                value={rationale}
                onChange={(e) => setRationale(e.target.value)}
              />
            )}
          </Field>
          <div className="flex items-center justify-between gap-3">
            <span className="text-[12px] text-muted tabular-nums">{rationale.trim().length}/15 characters minimum</span>
            <div className="flex gap-2">
              {final && <Button type="button" variant="ghost" onClick={() => setEditing(false)}>Cancel</Button>}
              <Button type="submit" busy={busy}>Record {decisionVerb[decision].toLowerCase()}</Button>
            </div>
          </div>
        </form>
      ) : (
        canDecide && final && (
          <Button variant="secondary" className="justify-self-start" onClick={() => setEditing(true)}>Change decision</Button>
        )
      )}
      {!canDecide && <p className="text-[13px] text-muted">This decision is final. An administrator can change it if needed.</p>}

      {app.decisions && app.decisions.length > 0 && (
        <ol className="grid gap-4 border-l border-line pl-5">
          {app.decisions.map((d) => (
            <li key={d.id} className="relative">
              <span className="absolute top-2 -left-[24.5px] size-2 rounded-full bg-heading ring-4 ring-white" aria-hidden="true" />
              <p className="text-heading"><span className="font-medium">{statusLabel[d.decision]}</span> by {d.decided_by_name}</p>
              <p className="text-[13px] text-muted">{date(d.created_at, true)}</p>
              <p className="mt-1">{d.rationale}</p>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

