import { AlertTriangle, DatabaseZap, FlaskConical, Waves } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { cn } from "../lib/cn";
import { useSession } from "../lib/session";

export interface ServiceStatus {
  latency_breach: boolean;
  error_breach: boolean;
  batch_paused: boolean;
  database_ok: boolean;
  drift_alerts: string[];
  drills_active: string[];
  build: { commit: string; built_at: string | null; version: string };
}

/** Polls /api/status and shows what an officer needs to know right now. Quiet when all is well. */
export function StatusBanner() {
  const { user } = useSession();
  const [s, setS] = useState<ServiceStatus | null>(null);

  useEffect(() => {
    let live = true;
    const load = () => api<ServiceStatus>("/api/status").then((d) => live && setS(d)).catch(() => undefined);
    load();
    const t = setInterval(load, 10_000);
    return () => { live = false; clearInterval(t); };
  }, []);

  if (!s) return null;
  const items: { key: string; tone: "warn" | "bad"; icon: ReactNode; text: ReactNode }[] = [];
  if (!s.database_ok) items.push({ key: "db", tone: "bad", icon: <DatabaseZap className="size-4" />, text: "Records can't be reached. You can still score applications, but they won't be saved." });
  if (s.latency_breach || s.error_breach) items.push({
    key: "slo", tone: "warn", icon: <AlertTriangle className="size-4" />,
    text: `The service is under heavy load${s.error_breach ? " and returning errors" : ""}. Batch scoring is paused; single assessments still work.`,
  });
  if (s.drift_alerts.length) items.push({
    key: "drift", tone: "warn", icon: <Waves className="size-4" />,
    text: <>Recent applications have drifted from the training data ({s.drift_alerts.join(", ")}). Treat new scores with care. <Link to="/monitoring" className="underline underline-offset-2">See monitoring</Link></>,
  });
  if (s.drills_active.length && user?.role === "admin") items.push({
    key: "drill", tone: "warn", icon: <FlaskConical className="size-4" />,
    text: <>Drill running: {s.drills_active.join(", ")}. <Link to="/operations" className="underline underline-offset-2">Open operations</Link></>,
  });
  if (!items.length) return null;

  return (
    <div className="mx-auto mb-10 grid w-full max-w-wide gap-2" role="status" aria-live="polite">
      {items.map((i) => (
        <div key={i.key} className={cn("flex items-start gap-2.5 rounded-xl px-4 py-2.5 text-[14px] leading-5", i.tone === "bad" ? "bg-[#f6e9e5] text-high" : "bg-[#f5eedf] text-[#7a5518]")}>
          <span className="mt-0.5 shrink-0">{i.icon}</span>
          <span>{i.text}</span>
        </div>
      ))}
    </div>
  );
}
