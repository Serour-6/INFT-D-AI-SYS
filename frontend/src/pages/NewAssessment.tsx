import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { DecisionPanel, ScoreResult } from "../components/Assessment";
import { Button, Dl, ErrorNote, Field, Loading, PageHeader, Section } from "../components/ui";
import { api } from "../lib/api";
import { featureLabel, featureValue, SAMPLE } from "../lib/format";
import { useSession } from "../lib/session";
import type { Application, FeatureName, FieldSpec } from "../lib/types";

const GROUPS: { title: string; fields: FeatureName[] }[] = [
  { title: "The loan", fields: ["loan_amount", "interest_rate", "term_months"] },
  { title: "Income and debt", fields: ["annual_income", "debt_to_income"] },
  { title: "Credit record", fields: ["credit_history_years", "delinquencies_2y", "revolving_utilization"] },
];

type Values = Record<FeatureName, string>;
const empty = Object.fromEntries(Object.keys(SAMPLE).map((k) => [k, ""])) as Values;

function validate(spec: FieldSpec, raw: string): string | null {
  if (raw.trim() === "") return "Required.";
  const v = Number(raw);
  if (!Number.isFinite(v)) return "Enter a number.";
  if (spec.integer && !Number.isInteger(v)) return "Enter a whole number.";
  if (v < spec.min || v > spec.max) return `Enter a value from ${spec.min.toLocaleString()} to ${spec.max.toLocaleString()}.`;
  return null;
}

export default function NewAssessment() {
  const { config } = useSession();
  const [values, setValues] = useState<Values>(empty);
  const [touched, setTouched] = useState<Partial<Record<FeatureName, boolean>>>({});
  const [result, setResult] = useState<Application | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const resultRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (result) resultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [result?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!config) return <Loading />;
  const specs = Object.fromEntries(config.fields.map((f) => [f.name, f])) as Record<FeatureName, FieldSpec>;
  const errors = Object.fromEntries(config.fields.map((f) => [f.name, validate(f, values[f.name])])) as Record<FeatureName, string | null>;
  const valid = Object.values(errors).every((e) => !e);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setTouched(Object.fromEntries(config!.fields.map((f) => [f.name, true])));
    if (!valid) return;
    setBusy(true);
    setError(null);
    try {
      const body = Object.fromEntries(Object.entries(values).map(([k, v]) => [k, Number(v)]));
      setResult(await api<Application>("/api/applications", { method: "POST", json: body }));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    setResult(null);
    setValues(empty);
    setTouched({});
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  if (result && result.saved === false) {
    return (
      <div ref={resultRef} className="grid gap-20 scroll-mt-8">
        <PageHeader title="Scored, not saved">
          Records can't be reached right now, so this estimate wasn't stored and can't take a decision yet. Note the figures and score it again once records are back.
        </PageHeader>
        <Section n={1} title="Estimate"><ScoreResult app={result} /></Section>
        <div className="mx-auto flex w-full max-w-content flex-wrap gap-3">
          <Button onClick={() => setResult(null)}>Back to the form</Button>
        </div>
      </div>
    );
  }

  if (result) {
    return (
      <div ref={resultRef} className="grid gap-20 scroll-mt-8">
        <PageHeader title={`${result.reference} scored`}>
          Saved to the review queue. Record your decision now, or come back to it from Applications.
        </PageHeader>
        <Section n={1} title="Estimate"><ScoreResult app={result} /></Section>
        <Section n={2} title="Your decision"><DecisionPanel app={result} onDecided={setResult} /></Section>
        <Section n={3} title="What was entered">
          <Dl rows={GROUPS.flatMap((g) => g.fields).map((f) => [featureLabel[f], featureValue(f, result[f])])} labelWidth={150} />
        </Section>
        <div className="mx-auto flex w-full max-w-content flex-wrap gap-3">
          <Button onClick={reset}>Assess another application</Button>
          <Link to={`/applications/${result.id}`} className="inline-flex h-10 items-center rounded-full px-4 text-[14px] font-medium text-muted hover:bg-[#f1f0ec] hover:text-heading">
            Open record
          </Link>
        </div>
      </div>
    );
  }

  return (
    <form onSubmit={submit} noValidate className="grid gap-16">
      <PageHeader title="New assessment">
        Enter the application's figures to get a default risk estimate. Use synthetic values only; never real applicant data.
        <div className="mt-4">
          <button type="button" className="rounded-full bg-[#f1f0ec] px-3 py-1 text-[13px] font-medium text-heading hover:bg-[#e8e7e2]"
            onClick={() => { setValues(Object.fromEntries(Object.entries(SAMPLE).map(([k, v]) => [k, String(v)])) as Values); setTouched({}); }}>
            Fill in the sample application
          </button>
        </div>
      </PageHeader>

      {GROUPS.map((g, i) => (
        <Section key={g.title} n={i + 1} title={g.title}>
          <div className="grid gap-5 sm:grid-cols-2">
            {g.fields.map((name) => {
              const s = specs[name];
              const err = touched[name] ? errors[name] : null;
              return (
                <Field key={name} label={s.label} error={err} hint={<>{s.help}. <span className="whitespace-nowrap">{s.min.toLocaleString()} to {s.max.toLocaleString()}</span></>}>
                  {(id, d) => (
                    <div className="relative">
                      <input
                        id={id}
                        aria-describedby={d}
                        aria-invalid={!!err}
                        className={`input pr-20 ${s.unit === "$" ? "pl-7" : ""}`}
                        type="number"
                        inputMode={s.integer ? "numeric" : "decimal"}
                        step={s.integer ? 1 : "any"}
                        min={s.min}
                        max={s.max}
                        value={values[name]}
                        onChange={(e) => setValues((v) => ({ ...v, [name]: e.target.value }))}
                        onBlur={() => setTouched((t) => ({ ...t, [name]: true }))}
                      />
                      <span className={`pointer-events-none absolute top-1/2 -translate-y-1/2 text-[13px] text-muted ${s.unit === "$" ? "left-3" : "right-3"}`}>{s.unit}</span>
                    </div>
                  )}
                </Field>
              );
            })}
          </div>
        </Section>
      ))}

      <div className="mx-auto grid w-full max-w-content gap-4">
        {error && <ErrorNote>{error}</ErrorNote>}
        <div className="flex flex-wrap items-center gap-4">
          <Button type="submit" busy={busy}>Score application</Button>
          <span className="text-[13px] text-muted">The estimate supports your review. It doesn't approve or decline anything.</span>
        </div>
      </div>
    </form>
  );
}
