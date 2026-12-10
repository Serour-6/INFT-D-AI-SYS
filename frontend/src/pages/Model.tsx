import type { ReactNode } from "react";
import { Dl, ErrorNote, Loading, PageHeader, Section } from "../components/ui";
import { cn } from "../lib/cn";
import { useLoad } from "../lib/session";

interface ModelInfo {
  version: string;
  available_versions: string[];
  metrics: Record<string, { auc: number; brier: number; test_n: number; default_rate: number }>;
  features: { name: string; label: string; unit: string; weight: number; training_mean: number }[];
  band_thresholds: { medium: number; high: number };
  model_card: string | null;
}

/** Just enough Markdown for the model card: headings, paragraphs, bullets and bold. */
function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith("**") ? <strong key={i} className="font-medium text-heading">{part.slice(2, -2)}</strong> : part,
  );
}

function Markdown({ source }: { source: string }) {
  const blocks = source.split(/\n{2,}/).map((b) => b.trim()).filter(Boolean);
  return (
    <div className="grid gap-4">
      {blocks.map((b, i) => {
        if (b.startsWith("# ")) return null; // title is shown by the page
        if (b.startsWith("#")) return <h3 key={i} className="mt-2 font-medium text-heading">{b.replace(/^#+\s*/, "")}</h3>;
        if (/^[-*] /m.test(b)) return <ul key={i} className="grid list-disc gap-1 pl-5">{b.split("\n").map((l, j) => <li key={j}>{inline(l.replace(/^[-*]\s*/, ""))}</li>)}</ul>;
        const m = b.match(/^([A-Z][A-Za-z -]{2,30}):\s([\s\S]*)$/);
        if (m) return <p key={i}><span className="font-medium text-heading">{m[1]}:</span> {inline(m[2])}</p>;
        return <p key={i}>{inline(b)}</p>;
      })}
    </div>
  );
}

export default function ModelPage() {
  const { data, error } = useLoad<ModelInfo>("/api/model");
  if (error) return <div className="mx-auto max-w-content"><ErrorNote>{error}</ErrorNote></div>;
  if (!data) return <Loading />;
  const current = data.metrics[data.version];
  const maxW = Math.max(...data.features.map((f) => Math.abs(f.weight)));
  const sorted = [...data.features].sort((a, b) => Math.abs(b.weight) - Math.abs(a.weight));

  return (
    <div className="grid gap-20">
      <PageHeader title={`Model ${data.version}`}>
        A logistic regression trained on 6,000 synthetic applications. It estimates the chance of default; officers make the decision.
      </PageHeader>

      <Section n={1} title="Performance on held-out data">
        <div className="overflow-x-auto no-scrollbar">
          <table className="w-full text-left">
            <thead className="text-[13px] text-muted">
              <tr className="border-b border-line"><th className="py-2 pr-4 font-normal">Version</th><th className="py-2 pr-4 text-right font-normal">AUC</th><th className="py-2 pr-4 text-right font-normal">Brier score</th><th className="py-2 text-right font-normal">Test rows</th></tr>
            </thead>
            <tbody className="tabular-nums">
              {data.available_versions.map((v) => (
                <tr key={v} className="border-b border-line/70">
                  <td className="py-3 pr-4 font-medium text-heading">{v}{v === data.version && <span className="ml-2 rounded-full bg-[#f1f0ec] px-2 py-0.5 text-[11px] text-muted">Serving</span>}</td>
                  <td className="py-3 pr-4 text-right">{data.metrics[v]?.auc.toFixed(4)}</td>
                  <td className="py-3 pr-4 text-right">{data.metrics[v]?.brier.toFixed(4)}</td>
                  <td className="py-3 text-right">{data.metrics[v]?.test_n.toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-4 text-muted">
          AUC is the chance the model ranks a defaulting application above a repaying one. A lower Brier score means better-calibrated probabilities.
          The holdout default rate is {(current.default_rate * 100).toFixed(1)}%. To roll back, restart the service with MODEL_VERSION=v0.
        </p>
      </Section>

      <Section n={2} title="What the model weighs">
        <ul className="grid gap-3">
          {sorted.map((f) => {
            const w = (Math.abs(f.weight) / maxW) * 50;
            const up = f.weight > 0;
            return (
              <li key={f.name} className="grid grid-cols-[150px_minmax(0,1fr)] items-center gap-4 compact:grid-cols-[110px_minmax(0,1fr)]">
                <span className="text-[13px] text-heading">{f.label}</span>
                <span className="relative h-5">
                  <span className="absolute inset-y-0 left-1/2 w-px bg-line" aria-hidden="true" />
                  <span className={cn("absolute top-1.5 h-2 rounded-full", up ? "bg-high/75" : "bg-low/75")}
                    style={up ? { left: "50%", width: `${w}%` } : { right: "50%", width: `${w}%` }} />
                  <span className="sr-only">{up ? "Raises" : "Lowers"} risk, weight {f.weight}</span>
                </span>
              </li>
            );
          })}
        </ul>
        <div className="mt-3 flex justify-between pl-[166px] text-[12px] text-muted compact:pl-[126px]"><span>Lowers risk</span><span>Raises risk</span></div>
        <p className="mt-4 text-muted">Standardized coefficients: how much one standard deviation of each input moves the log-odds of default.</p>
      </Section>

      <Section n={3} title="Risk bands">
        <Dl labelWidth={150} rows={[
          ["Low", `Below ${data.band_thresholds.medium * 100}% default probability`],
          ["Medium", `${data.band_thresholds.medium * 100}% to under ${data.band_thresholds.high * 100}%`],
          ["High", `${data.band_thresholds.high * 100}% and above`],
        ]} />
      </Section>

      {data.model_card && (
        <Section n={4} title="Model card"><Markdown source={data.model_card} /></Section>
      )}
    </div>
  );
}
