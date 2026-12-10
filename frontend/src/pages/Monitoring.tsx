import { RefreshCw } from "lucide-react";
import { Button, Dl, ErrorNote, Loading, PageHeader, Section } from "../components/ui";
import { cn } from "../lib/cn";
import { num } from "../lib/format";
import { useLoad } from "../lib/session";

interface Monitoring {
  health: { status: string; model_version: string; uptime_s: number };
  metrics: { requests: number; error_rate: number; p95_latency_ms: number };
  drift: { feature: string; label: string; psi: number; reference_mean: number; current_mean: number }[] | null;
  drift_sample: number;
  drift_min_sample: number;
  psi_threshold: number;
  alerts: string[];
  score_histogram: number[];
}

function uptime(s: number) {
  if (s < 3600) { const m = Math.max(1, Math.round(s / 60)); return `${m} ${m === 1 ? "minute" : "minutes"}`; }
  if (s < 86400) return `${(s / 3600).toFixed(1)} hours`;
  return `${(s / 86400).toFixed(1)} days`;
}

export default function MonitoringPage() {
  const { data, error, reload } = useLoad<Monitoring>("/api/monitoring");
  if (error) return <div className="mx-auto max-w-content"><ErrorNote>{error}</ErrorNote></div>;
  if (!data) return <Loading />;
  const scale = Math.max(data.psi_threshold * 1.6, ...(data.drift ?? []).map((d) => d.psi));
  const histMax = Math.max(...data.score_histogram, 1);

  return (
    <div className="grid gap-20">
      <PageHeader title="Monitoring">
        Service health since the last restart, and whether recent applications still look like the data the model learned from.
        <div className="mt-4"><Button variant="secondary" className="h-8 px-3.5 text-[13px]" onClick={reload}><RefreshCw className="size-3.5" /> Refresh</Button></div>
      </PageHeader>

      <Section n={1} title="Service">
        <div className="mb-6 flex items-center gap-2 text-heading">
          <span className={cn("size-2.5 rounded-full", data.health.status === "ok" ? "bg-low" : "bg-high")} />
          {data.health.status === "ok" ? "Healthy" : "Unhealthy"}, serving model {data.health.model_version}
        </div>
        <Dl labelWidth={150} rows={[
          ["Up for", uptime(data.health.uptime_s)],
          ["Requests", `${num(data.metrics.requests)} in the last 1,000-request window`],
          ["Error rate", `${(data.metrics.error_rate * 100).toFixed(1)}%`],
          ["95th percentile", `${data.metrics.p95_latency_ms} ms`],
        ]} />
        <p className="mt-4 text-[12px] leading-5 text-muted">Counters live in memory and reset when the service restarts. Client errors such as rejected inputs count toward the error rate.</p>
      </Section>

      <Section n={2} title="Input drift">
        {!data.drift ? (
          <p className="text-muted">
            Drift needs at least {data.drift_min_sample} scored applications to compare; there are {data.drift_sample} so far.
          </p>
        ) : (
          <>
            <p className={cn("mb-6", data.alerts.length ? "text-high" : "text-muted")}>
              {data.alerts.length
                ? `${data.alerts.join(", ")} ${data.alerts.length === 1 ? "has" : "have"} shifted past the alert line. Review recent applications before trusting new scores.`
                : `No feature has shifted past the alert line across the last ${data.drift_sample} applications.`}
            </p>
            <ul className="grid gap-3">
              {data.drift.map((d) => {
                const alert = d.psi > data.psi_threshold;
                return (
                  <li key={d.feature} className="grid grid-cols-[150px_minmax(0,1fr)_56px] items-center gap-4 compact:grid-cols-[110px_minmax(0,1fr)_48px]">
                    <span className="text-[13px] text-heading">{d.label}</span>
                    <span className="relative h-2 rounded-full bg-[#efeee9]" title={`Training mean ${d.reference_mean}, recent mean ${d.current_mean}`}>
                      <span className={cn("absolute inset-y-0 left-0 rounded-full", alert ? "bg-high" : "bg-heading/70")} style={{ width: `${Math.min(100, (d.psi / scale) * 100)}%` }} />
                      <span className="absolute -top-1 -bottom-1 w-px bg-high/60" style={{ left: `${(data.psi_threshold / scale) * 100}%` }} aria-hidden="true" />
                    </span>
                    <span className={cn("text-right text-[13px] tabular-nums", alert ? "font-medium text-high" : "text-muted")}>{d.psi.toFixed(3)}</span>
                  </li>
                );
              })}
            </ul>
            <p className="mt-4 text-[12px] leading-5 text-muted">
              Population stability index against the training reference. The red line marks the {data.psi_threshold} alert threshold.
            </p>
          </>
        )}
      </Section>

      <Section n={3} title="Score distribution">
        <figure>
          <div className="relative flex h-32 items-end gap-1.5" role="img" aria-label={`Recent scores by 10% bucket: ${data.score_histogram.join(", ")}`}>
            {data.score_histogram.map((c, i) => (
              <div key={i} className="flex h-full flex-1 flex-col justify-end">
                <div className={cn("rounded-[4px]", i < 2 ? "bg-low/70" : i < 4 ? "bg-medium/70" : "bg-high/70")} style={{ height: `${Math.max(2, (c / histMax) * 100)}%` }} />
              </div>
            ))}
          </div>
          <figcaption className="mt-2 flex justify-between text-[12px] text-muted tabular-nums">
            <span>0%</span><span>20%</span><span>40%</span><span>60%</span><span>80%</span><span>100%</span>
          </figcaption>
        </figure>
        <p className="mt-4 text-muted">Recent estimated default probabilities in 10% buckets, coloured by the band they fall in.</p>
      </Section>
    </div>
  );
}
