import { BarChart3, FileStack, FileUp, Sigma } from "lucide-react";
import { Link } from "react-router-dom";
import { Folder } from "../components/Folder";
import { GlassOrb, type Texture } from "../components/Orb";
import { BandBadge, Empty, ErrorNote, Loading, Section, StatusBadge } from "../components/ui";
import { date, pct, relative } from "../lib/format";
import { useLoad, useSession } from "../lib/session";
import type { Application, Band, Status } from "../lib/types";

interface Dashboard {
  total: number;
  average_probability: number | null;
  status: Record<Status, number>;
  bands: Record<Band, number>;
  decided_today: number;
  volume: { date: string; count: number }[];
  queue: Application[];
  recent: Application[];
}

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
}

export default function Overview() {
  const { user } = useSession();
  const { data, error } = useLoad<Dashboard>("/api/dashboard");
  if (error) return <div className="mx-auto max-w-content"><ErrorNote>{error}</ErrorNote></div>;
  if (!data) return <Loading />;

  const waiting = data.status.pending + data.status.referred;
  const firstName = user?.name.split(" ")[0] ?? "";

  return (
    <div className="grid gap-20">
      <header className="mx-auto w-full max-w-content">
        <h1 className="text-[22px] leading-8 font-medium tracking-[-0.015em] text-heading">{greeting()}, {firstName}.</h1>
        <p className="mt-2 text-muted text-balance">
          {waiting === 0
            ? "Nothing is waiting for review. Score a new application to start."
            : `${waiting} ${waiting === 1 ? "application is" : "applications are"} waiting for a decision${data.decided_today ? `, and ${data.decided_today} ${data.decided_today === 1 ? "has" : "have"} been decided today` : ""}.`}
        </p>
      </header>

      <Section n={1} title="Review queue" aside={<Link to="/applications?status=pending" className="text-[13px] text-muted hover:text-heading">See all</Link>}>
        {data.queue.length === 0 ? (
          <Empty title="The queue is clear" action={<Link to="/new" className="font-medium text-heading underline underline-offset-4">Score an application</Link>}>
            New and referred applications appear here, highest risk first.
          </Empty>
        ) : (
          <ul className="grid gap-1">
            {data.queue.map((a) => (
              <li key={a.id}>
                <Link to={`/applications/${a.id}`} className="-mx-3 grid grid-cols-[88px_minmax(0,1fr)_auto] items-center gap-4 rounded-xl px-3 py-2 hover:bg-[#f7f7f4]">
                  <span className="text-muted tabular-nums">{relative(a.created_at)}</span>
                  <span className="min-w-0">
                    <span className="block font-medium text-heading">{a.reference}</span>
                    <span className="block text-[13px] text-muted">{pct(a.default_probability)} default probability</span>
                  </span>
                  <span className="flex flex-col items-end gap-1"><BandBadge band={a.risk_band} short />{a.status === "referred" && <StatusBadge status="referred" />}</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section n={2} title="Risk mix">
        <RiskMix bands={data.bands} total={data.total} avg={data.average_probability} />
      </Section>

      <Section n={3} title="Last 14 days">
        <Volume volume={data.volume} />
        <dl className="mt-6 grid grid-cols-2 gap-x-8 gap-y-3 sm:grid-cols-4">
          {(["pending", "approved", "declined", "referred"] as Status[]).map((s) => (
            <div key={s}>
              <dt className="text-[13px] text-muted">{{ pending: "Awaiting", approved: "Approved", declined: "Declined", referred: "Referred" }[s]}</dt>
              <dd className="text-[20px] leading-7 font-medium text-heading tabular-nums">{data.status[s]}</dd>
            </div>
          ))}
        </dl>
      </Section>

      <Section n={4} title="Start something">
        <div className="grid grid-cols-2 gap-x-6 gap-y-8 pt-2">
          <Folder to="/new" label="Assess" caption="Score one application" icon={<Sigma className="size-4" />} />
          <Folder to="/batch" label="Batch" caption="Upload a CSV" icon={<FileUp className="size-4" />} />
          <Folder to="/applications" label="Records" caption="Search and export" icon={<FileStack className="size-4" />} />
          <Folder to="/monitoring" label="Monitor" caption="Drift and service health" icon={<BarChart3 className="size-4" />} />
        </div>
      </Section>

      {data.recent.length > 0 && (
        <Section n={5} title="Recently scored">
          <dl className="grid gap-3">
            {data.recent.map((a) => (
              <div key={a.id} className="grid grid-cols-[88px_minmax(0,1fr)] gap-[18px] sm:gap-[35px]">
                <dt className="text-muted tabular-nums">{date(a.created_at)}</dt>
                <dd className="min-w-0">
                  <Link to={`/applications/${a.id}`} className="font-medium text-heading hover:underline hover:underline-offset-4">{a.reference}</Link>
                  <span className="block text-[13px] text-muted">{pct(a.default_probability)} · {a.source === "batch" ? `Batch ${a.batch_id}` : "Single assessment"}</span>
                </dd>
              </div>
            ))}
          </dl>
        </Section>
      )}
    </div>
  );
}

const BAND_TEXTURE: Record<Band, Texture> = { low: "moss", medium: "dune", high: "copper" };

function RiskMix({ bands, total, avg }: { bands: Record<Band, number>; total: number; avg: number | null }) {
  if (!total) return <p className="text-muted">No applications have been scored yet.</p>;
  const max = Math.max(...Object.values(bands), 1);
  return (
    <div>
      <div className="flex items-end justify-around gap-4 py-2">
        {(["low", "medium", "high"] as Band[]).map((b) => {
          const size = 44 + 76 * Math.sqrt(bands[b] / max);
          return (
            <div key={b} className="flex flex-col items-center gap-3">
              <GlassOrb texture={BAND_TEXTURE[b]} size={size} spin={b === "medium" ? 40 : 0} />
              <div className="text-center">
                <div className="text-[20px] leading-7 font-medium text-heading tabular-nums">{bands[b]}</div>
                <BandBadge band={b} short />
              </div>
            </div>
          );
        })}
      </div>
      <p className="mt-5 text-muted">
        {total} scored in total. The average estimated default probability is {avg !== null ? pct(avg) : "not available"}.
      </p>
    </div>
  );
}

function Volume({ volume }: { volume: { date: string; count: number }[] }) {
  const max = Math.max(...volume.map((v) => v.count), 1);
  return (
    <figure>
      <div className="flex h-28 items-end gap-1.5" role="img" aria-label={`Applications per day: ${volume.map((v) => `${date(v.date)} ${v.count}`).join(", ")}`}>
        {volume.map((v, i) => (
          <div key={v.date} className="group relative flex h-full flex-1 flex-col justify-end">
            <div
              className={`w-full rounded-[4px] ${i === volume.length - 1 ? "bg-heading" : "bg-[#d9d8d2] group-hover:bg-[#b9b8b1]"}`}
              style={{ height: `${Math.max(3, (v.count / max) * 100)}%` }}
            />
            <span className="pointer-events-none absolute bottom-[calc(100%+6px)] left-1/2 -translate-x-1/2 rounded-[7px] bg-black px-2 py-1 text-[11px] whitespace-nowrap text-white opacity-0 group-hover:opacity-100">
              {date(v.date)}: {v.count}
            </span>
          </div>
        ))}
      </div>
      <figcaption className="mt-2 flex justify-between text-[12px] text-muted">
        <span>{date(volume[0].date)}</span><span>Today</span>
      </figcaption>
    </figure>
  );
}
