import { Pause, Play } from "lucide-react";
import { useEffect, useState } from "react";
import { Button, ErrorNote, Loading, PageHeader, Section, useToast } from "../components/ui";
import { api } from "../lib/api";
import { cn } from "../lib/cn";
import { relative } from "../lib/format";

interface Window { requests: number; requests_per_s: number; p95_latency_ms: number; server_error_rate: number; rate_limited: number; shed: number }
interface Point { t: number; requests_per_s: number; p95_latency_ms: number; errors: number; rate_limited: number }
interface Drill { name: string; label: string; help: string; active: boolean; started_at: number | null }
interface BackupItem { key: string; name: string; bytes: number; created_at: number | null; records: number | null }
interface Ops {
  build: { commit: string; built_at: string | null; version: string };
  model_version: string;
  uptime_s: number;
  slo: { latency_breach: boolean; error_breach: boolean; window: Window; slo: { p95_latency_ms: number; server_error_rate: number } };
  series: Point[];
  rate_limit: { per_s: number; burst: number };
  drills_enabled: boolean;
  drills: Drill[];
  database_ok: boolean;
  drift_alerts: string[];
  backups: {
    store: "s3" | "local"; location: string; interval_s: number; survives_server_loss: boolean;
    last_backup: { key: string; records: number; created_at: number; duration_ms: number } | null;
    last_error: string | null;
    recovery: { key: string; records: number; restore_ms: number; downtime_s: number | null; restored_at: number; last_heartbeat: number | null } | null;
    items: BackupItem[];
    list_error: string | null;
  };
  timeline: { time: number; text: string; kind: "alert" | "ok" | "info" }[];
}

const ago = (unix: number) => relative(new Date(unix * 1000).toISOString());
const clock = (unix: number) => new Date(unix * 1000).toLocaleTimeString("en-CA", { hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" });
const duration = (s: number) => (s < 90 ? `${Math.round(s)} s` : s < 5400 ? `${Math.floor(s / 60)} min ${Math.round(s % 60)} s` : `${(s / 3600).toFixed(1)} h`);

export default function Operations() {
  const toast = useToast();
  const [data, setData] = useState<Ops | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [live, setLive] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [confirmRestore, setConfirmRestore] = useState<string | null>(null);

  const load = () => api<Ops>("/api/ops").then((d) => { setData(d); setError(null); }).catch((e: Error) => setError(e.message));
  useEffect(() => {
    load();
    if (!live) return;
    const t = setInterval(load, 2000);
    return () => clearInterval(t);
  }, [live]);

  async function act(key: string, fn: () => Promise<unknown>, done: string) {
    setBusy(key);
    try { await fn(); toast(done); await load(); } catch (e) { toast((e as Error).message, "error"); } finally { setBusy(null); }
  }

  if (!data) return error ? <div className="mx-auto max-w-content"><ErrorNote>{error}</ErrorNote></div> : <Loading />;
  const w = data.slo.window;
  const slo = data.slo.slo;
  const healthy = data.database_ok && !data.slo.latency_breach && !data.slo.error_breach;
  const b = data.backups;

  return (
    <div className="grid gap-20">
      <PageHeader title="Operations" wide>
        Live service health, incident drills and backups. Updates every two seconds.
        <div className="mt-4 flex flex-wrap items-center gap-2 text-[12px]">
          <span className="rounded-full bg-[#f1f0ec] px-3 py-1 font-medium text-heading">Commit {data.build.commit.slice(0, 7)}</span>
          <span className="rounded-full bg-[#f1f0ec] px-3 py-1 font-medium text-heading">Model {data.model_version}</span>
          <span className="rounded-full bg-[#f1f0ec] px-3 py-1 font-medium text-heading">Up {duration(data.uptime_s)}</span>
          <Button variant="ghost" className="h-7 px-2.5 text-[12px]" onClick={() => setLive(!live)} aria-pressed={!live}>
            {live ? <><Pause className="size-3.5" /> Pause updates</> : <><Play className="size-3.5" /> Resume updates</>}
          </Button>
        </div>
      </PageHeader>

      <Section n={1} title="Right now" wide>
        <div className={cn("mb-6 flex items-center gap-2.5 font-medium", healthy ? "text-low" : "text-high")}>
          <span className={cn("size-2.5 rounded-full", healthy ? "bg-low" : "bg-high")} />
          {healthy ? "Healthy and within SLO" : !data.database_ok ? "Degraded: records database unavailable" : "SLO breached"}
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Tile label="Requests per second" value={w.requests_per_s.toFixed(1)} />
          <Tile label="95th percentile" value={`${Math.round(w.p95_latency_ms).toLocaleString()} ms`} bad={data.slo.latency_breach} note={`Target ${slo.p95_latency_ms} ms`} />
          <Tile label="Server errors" value={`${(w.server_error_rate * 100).toFixed(1)}%`} bad={data.slo.error_breach} note={`Target under ${slo.server_error_rate * 100}%`} />
          <Tile label="Turned away" value={(w.rate_limited + w.shed).toLocaleString()} note={`Limit ${data.rate_limit.per_s}/s per client`} />
        </div>
        <p className="mt-3 text-[12px] text-muted">Last 30 seconds. Requests turned away by the rate limit don't count as errors or toward latency.</p>
      </Section>

      <Section n={2} title="Last three minutes" wide>
        <Chart series={data.series} target={slo.p95_latency_ms} />
      </Section>

      <Section n={3} title="Incident drills" wide>
        {!data.drills_enabled ? (
          <p className="text-muted">Drills are turned off on this server. Set DRILLS_ENABLED=1 to use them.</p>
        ) : (
          <ul className="grid gap-2">
            {data.drills.map((d) => (
              <li key={d.name} className={cn("flex items-center justify-between gap-4 rounded-2xl border px-4 py-3", d.active ? "border-[#e8c9a0] bg-[#fbf6ec]" : "border-line")}>
                <div className="min-w-0">
                  <p className="font-medium text-heading">{d.label}{d.active && d.started_at && <span className="ml-2 text-[12px] font-normal text-medium">running for {duration(Date.now() / 1000 - d.started_at)}</span>}</p>
                  <p className="text-[13px] text-muted">{d.help}</p>
                </div>
                <Button variant={d.active ? "primary" : "secondary"} busy={busy === d.name} className="h-8 px-3.5 text-[13px]"
                  onClick={() => act(d.name, () => api(`/api/ops/drills/${d.name}`, { method: "POST", json: { active: !d.active } }), d.active ? `${d.label} stopped` : `${d.label} started`)}>
                  {d.active ? "Stop drill" : "Start drill"}
                </Button>
              </li>
            ))}
          </ul>
        )}
        <p className="mt-3 text-[12px] text-muted">Drills end on their own after 15 minutes, and only administrators can run them. Traffic spikes come from the load test script, not from here.</p>
      </Section>

      <Section n={4} title="Backups and recovery" wide>
        {b.recovery && (
          <div className="mb-6 rounded-2xl bg-[#e9f0ea] px-5 py-4 text-low">
            <p className="font-medium">This server recovered from a backup when it started</p>
            <p className="mt-1 text-[14px]">
              {b.recovery.records} applications restored in {b.recovery.restore_ms} ms
              {b.recovery.downtime_s !== null && <> after about <span className="font-medium">{duration(b.recovery.downtime_s)}</span> without a server</>}.
              Backup {b.recovery.key.split("/").pop()}.
            </p>
          </div>
        )}
        {!b.survives_server_loss && (
          <p className="mb-4 rounded-xl bg-[#f5eedf] px-4 py-2.5 text-[14px] text-[#7a5518]">
            Backups are going to a folder on this server, so they won't survive losing it. Set BACKUP_S3_BUCKET to keep them in S3.
          </p>
        )}
        {b.last_error && <div className="mb-4"><ErrorNote>{b.last_error}</ErrorNote></div>}
        <dl className="grid gap-3">
          {[
            ["Stored in", b.location],
            ["Last backup", b.last_backup ? `${ago(b.last_backup.created_at)}, ${b.last_backup.records} applications` : "None yet this run"],
            ["Schedule", (() => { const m = Math.round(b.interval_s / 60); const u = m === 1 ? "minute" : "minutes"; return `Every ${m === 1 ? "" : `${m} `}${u}, so at most ${m} ${u} of work can be lost`; })()],
          ].map(([k, v]) => (
            <div key={k} className="grid grid-cols-[120px_minmax(0,1fr)] gap-[18px] sm:gap-[35px]">
              <dt className="text-muted">{k}</dt><dd className="min-w-0 break-words text-heading">{v}</dd>
            </div>
          ))}
        </dl>
        <div className="mt-6 flex flex-wrap gap-2">
          <Button busy={busy === "backup"} onClick={() => act("backup", () => api("/api/ops/backups", { method: "POST" }), "Backup taken")}>Back up now</Button>
        </div>
        {b.items.length > 0 && (
          <ul className="mt-6 grid gap-1">
            {b.items.map((i) => (
              <li key={i.key} className="-mx-3 flex flex-wrap items-center justify-between gap-3 rounded-xl px-3 py-2 hover:bg-[#f7f7f4]">
                <span>
                  <span className="text-heading">{i.created_at ? `${clock(i.created_at)}, ${ago(i.created_at)}` : i.name}</span>
                  <span className="ml-2 text-[13px] text-muted">{i.records ?? "?"} applications · {(i.bytes / 1024).toFixed(0)} KB</span>
                </span>
                {confirmRestore === i.key ? (
                  <span className="flex items-center gap-2 text-[13px]">
                    <span className="text-high">Replace all current records with this backup?</span>
                    <Button variant="danger" className="h-8 px-3 text-[13px]" busy={busy === "restore"}
                      onClick={() => act("restore", () => api("/api/ops/restore", { method: "POST", json: { key: i.key } }), "Backup restored").then(() => setConfirmRestore(null))}>
                      Restore
                    </Button>
                    <Button variant="ghost" className="h-8 text-[13px]" onClick={() => setConfirmRestore(null)}>Cancel</Button>
                  </span>
                ) : (
                  <Button variant="ghost" className="h-8 text-[13px]" onClick={() => setConfirmRestore(i.key)}>Restore this backup</Button>
                )}
              </li>
            ))}
          </ul>
        )}
        {b.list_error && <p className="mt-3 text-[13px] text-high">{b.list_error}</p>}
      </Section>

      <Section n={5} title="Incident timeline" wide>
        {data.timeline.length === 0 ? (
          <p className="text-muted">Nothing has happened since this server started.</p>
        ) : (
          <ol className="grid gap-2.5">
            {data.timeline.map((e, i) => (
              <li key={i} className="grid grid-cols-[84px_minmax(0,1fr)] items-baseline gap-4">
                <time className="text-[13px] text-muted tabular-nums">{clock(e.time)}</time>
                <span className="flex items-baseline gap-2">
                  <span className={cn("size-2 shrink-0 translate-y-[-1px] rounded-full", e.kind === "alert" ? "bg-high" : e.kind === "ok" ? "bg-low" : "bg-[#c9c8c2]")} aria-hidden="true" />
                  <span className="text-heading">{e.text}</span>
                </span>
              </li>
            ))}
          </ol>
        )}
      </Section>
    </div>
  );
}

function Tile({ label, value, note, bad }: { label: string; value: string; note?: string; bad?: boolean }) {
  return (
    <div className={cn("rounded-2xl px-4 py-3", bad ? "bg-[#f6e9e5]" : "bg-[#f7f7f4]")}>
      <p className="text-[12px] text-muted">{label}</p>
      <p className={cn("text-[22px] leading-8 font-medium tabular-nums", bad ? "text-high" : "text-heading")}>{value}</p>
      {note && <p className="text-[11px] text-muted">{note}</p>}
    </div>
  );
}

/** Latency line against the SLO target, with request volume as bars underneath. */
function Chart({ series, target }: { series: Point[]; target: number }) {
  const W = 760, H = 200, top = 12, chartH = 130, barTop = 160, barH = 32;
  const maxLat = Math.max(target * 1.6, ...series.map((p) => p.p95_latency_ms));
  const maxRps = Math.max(1, ...series.map((p) => p.requests_per_s));
  const x = (i: number) => (i / Math.max(1, series.length - 1)) * W;
  const y = (ms: number) => top + chartH - (ms / maxLat) * chartH;
  const line = series.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.p95_latency_ms).toFixed(1)}`).join(" ");
  const bw = W / series.length - 2;
  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={`95th percentile latency over three minutes against a ${target} ms target`}>
        <line x1={0} x2={W} y1={y(target)} y2={y(target)} stroke="#b4472f" strokeDasharray="5 5" strokeWidth={1} />
        <text x={W} y={y(target) - 6} textAnchor="end" fontSize={11} fill="#b4472f">{target} ms target</text>
        <path d={line} fill="none" stroke="#171717" strokeWidth={2} strokeLinejoin="round" />
        {series.map((p, i) => (
          <g key={p.t}>
            <rect x={(i * W) / series.length + 1} y={barTop + barH - (p.requests_per_s / maxRps) * barH} width={bw} height={(p.requests_per_s / maxRps) * barH} rx={2}
              fill={p.errors ? "#b4472f" : p.rate_limited ? "#a8792a" : "#d9d8d2"} />
          </g>
        ))}
      </svg>
      <figcaption className="mt-2 flex flex-wrap justify-between gap-2 text-[12px] text-muted">
        <span>Line: 95th percentile latency. Bars: requests per second (peak {maxRps.toFixed(1)}); ochre when some were rate limited, red when errors occurred.</span>
        <span>3 min ago to now</span>
      </figcaption>
    </figure>
  );
}
