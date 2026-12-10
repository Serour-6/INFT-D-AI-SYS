import { Download, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { DecisionPanel, ScoreResult } from "../components/Assessment";
import { BandBadge, Dl, Empty, ErrorNote, Loading, PageHeader, Pager, Section, StatusBadge } from "../components/ui";
import { date, featureLabel, featureValue, pct } from "../lib/format";
import { useLoad } from "../lib/session";
import type { Application, FeatureName } from "../lib/types";

const LIMIT = 20;

export function ApplicationList() {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const status = params.get("status") ?? "";
  const band = params.get("band") ?? "";
  const sort = params.get("sort") ?? "newest";
  const source = params.get("source") ?? "";
  const offset = Number(params.get("offset") ?? 0);
  const [q, setQ] = useState(params.get("q") ?? "");

  useEffect(() => {
    const t = setTimeout(() => set("q", q.trim()), 300);
    return () => clearTimeout(t);
  }, [q]); // eslint-disable-line react-hooks/exhaustive-deps

  function set(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value); else next.delete(key);
    if (key !== "offset") next.delete("offset");
    if (next.toString() !== params.toString()) setParams(next, { replace: true });
  }

  const query = new URLSearchParams({ limit: String(LIMIT), offset: String(offset), sort });
  if (status) query.set("status", status);
  if (band) query.set("band", band);
  if (source) query.set("source", source);
  if (params.get("q")) query.set("q", params.get("q")!);
  const { data, error } = useLoad<{ total: number; items: Application[] }>(`/api/applications?${query}`);
  const exportQuery = new URLSearchParams();
  if (status) exportQuery.set("status", status);
  if (band) exportQuery.set("band", band);

  return (
    <div className="grid gap-12">
      <PageHeader title="Applications" wide>Every scored application, with the officer's decision once it's made.</PageHeader>
      <div className="mx-auto w-full max-w-wide">
        <div className="mb-6 grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto_auto_auto]">
          <label className="relative">
            <span className="sr-only">Search by reference or batch</span>
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted" />
            <input className="input pl-9" placeholder="Search LR-00042 or a batch ID" value={q} onChange={(e) => setQ(e.target.value)} />
          </label>
          <select className="input sm:w-[150px]" aria-label="Status" value={status} onChange={(e) => set("status", e.target.value)}>
            <option value="">Any status</option>
            <option value="pending">Awaiting review</option>
            <option value="referred">Referred</option>
            <option value="approved">Approved</option>
            <option value="declined">Declined</option>
          </select>
          <select className="input sm:w-[140px]" aria-label="Risk band" value={band} onChange={(e) => set("band", e.target.value)}>
            <option value="">Any risk</option>
            <option value="low">Low risk</option>
            <option value="medium">Medium risk</option>
            <option value="high">High risk</option>
          </select>
          <select className="input sm:w-[140px]" aria-label="Sort" value={sort} onChange={(e) => set("sort", e.target.value)}>
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
            <option value="riskiest">Highest risk</option>
            <option value="safest">Lowest risk</option>
          </select>
        </div>

        <div className="mb-3 flex items-center justify-between text-[13px] text-muted">
          <span className="tabular-nums">{data ? `${data.total} ${data.total === 1 ? "application" : "applications"}` : " "}</span>
          <a href={`/api/applications/export.csv?${exportQuery}`} className="inline-flex items-center gap-1.5 rounded-full px-3 py-1 font-medium hover:bg-[#f1f0ec] hover:text-heading">
            <Download className="size-3.5" /> Export CSV
          </a>
        </div>

        {error && <ErrorNote>{error}</ErrorNote>}
        {!data && !error && <Loading />}
        {data && data.items.length === 0 && (
          <Empty title="No applications match" action={<Link to="/new" className="font-medium text-heading underline underline-offset-4">Score an application</Link>}>
            Clear a filter or search for a different reference.
          </Empty>
        )}
        {data && data.items.length > 0 && (
          <div className="-mx-5 overflow-x-auto px-5 no-scrollbar">
            <table className="w-full min-w-[620px] text-left">
              <thead className="text-[13px] text-muted">
                <tr className="border-b border-line">
                  <th className="py-2 pr-4 font-normal">Reference</th>
                  <th className="py-2 pr-4 font-normal">Scored</th>
                  <th className="py-2 pr-4 text-right font-normal">Probability</th>
                  <th className="py-2 pr-4 font-normal">Risk</th>
                  <th className="py-2 pr-4 font-normal">Status</th>
                  <th className="py-2 font-normal">Source</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((a) => (
                  <tr key={a.id} className="cursor-pointer border-b border-line/70 hover:bg-[#f7f7f4]" onClick={() => navigate(`/applications/${a.id}`)}>
                    <td className="py-3 pr-4"><Link to={`/applications/${a.id}`} className="font-medium text-heading" onClick={(e) => e.stopPropagation()}>{a.reference}</Link></td>
                    <td className="py-3 pr-4 text-muted tabular-nums">{date(a.created_at)}</td>
                    <td className="py-3 pr-4 text-right text-heading tabular-nums">{pct(a.default_probability)}</td>
                    <td className="py-3 pr-4"><BandBadge band={a.risk_band} short /></td>
                    <td className="py-3 pr-4"><StatusBadge status={a.status} /></td>
                    <td className="py-3 text-[13px] text-muted">{a.source === "batch" ? a.batch_id : "Single"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {data && <Pager total={data.total} limit={LIMIT} offset={offset} onChange={(o) => set("offset", String(o))} />}
      </div>
    </div>
  );
}

const FIELD_ORDER: FeatureName[] = ["loan_amount", "interest_rate", "term_months", "annual_income", "debt_to_income", "credit_history_years", "delinquencies_2y", "revolving_utilization"];

export function ApplicationDetail() {
  const { id } = useParams();
  const { data, error, setData } = useLoad<Application>(`/api/applications/${id}`);
  if (error) return <div className="mx-auto max-w-content"><ErrorNote>{error}</ErrorNote></div>;
  if (!data) return <Loading />;
  return (
    <div className="grid gap-20">
      <PageHeader title={data.reference} back={{ to: "/applications", label: "Applications" }}>
        Scored {date(data.created_at, true)}{data.created_by_name ? ` by ${data.created_by_name}` : ""}
        {data.source === "batch" ? ` in batch ${data.batch_id}` : ""}.
      </PageHeader>
      <Section n={1} title="Estimate"><ScoreResult app={data} /></Section>
      <Section n={2} title="Decision"><DecisionPanel app={data} onDecided={setData} /></Section>
      <Section n={3} title="Application">
        <Dl rows={FIELD_ORDER.map((f) => [featureLabel[f], featureValue(f, data[f])])} labelWidth={150} />
      </Section>
    </div>
  );
}
