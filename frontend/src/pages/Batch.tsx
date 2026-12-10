import { FileUp } from "lucide-react";
import { useRef, useState, type DragEvent } from "react";
import { Link } from "react-router-dom";
import { BandBadge, Button, ErrorNote, PageHeader, Section, useToast } from "../components/ui";
import { api } from "../lib/api";
import { cn } from "../lib/cn";
import { pct } from "../lib/format";
import type { Band } from "../lib/types";

const COLUMNS = ["annual_income", "loan_amount", "interest_rate", "term_months", "debt_to_income", "credit_history_years", "delinquencies_2y", "revolving_utilization"];
const TEMPLATE = `${COLUMNS.join(",")}\n70000,15000,12,36,20,10,0,35\n52000,30000,18,60,38,3,2,80\n120000,8000,7.5,36,9,22,0,12\n`;

interface BatchResult {
  batch_id: string;
  scored: number;
  rejected: { line: number; field: string; error: string }[];
  bands: Record<Band, number>;
  items: { id: number; reference: string; default_probability: number; risk_band: Band }[];
}

export default function Batch() {
  const toast = useToast();
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<BatchResult | null>(null);

  function pick(f: File | undefined) {
    if (!f) return;
    setError(null);
    setResult(null);
    if (!f.name.toLowerCase().endsWith(".csv")) return setError("Choose a .csv file.");
    if (f.size > 2_000_000) return setError("The file is larger than 2 MB. Split it into smaller batches.");
    setFile(f);
  }

  function onDrop(e: DragEvent) {
    e.preventDefault();
    setDragging(false);
    pick(e.dataTransfer.files[0]);
  }

  async function run() {
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api<BatchResult>("/api/batch", { method: "POST", json: { csv: await file.text(), filename: file.name } });
      setResult(res);
      toast(`Scored ${res.scored} ${res.scored === 1 ? "application" : "applications"}`);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const templateHref = `data:text/csv;charset=utf-8,${encodeURIComponent(TEMPLATE)}`;

  return (
    <div className="grid gap-16">
      <PageHeader title="Batch scoring">
        Score up to 500 applications from a CSV. Every row lands in the review queue; nothing is decided automatically.
      </PageHeader>

      <Section n={1} title="Choose a file">
        <div
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={cn(
            "flex flex-col items-center gap-3 rounded-2xl border border-dashed px-6 py-10 text-center transition-colors",
            dragging ? "border-heading bg-[#f7f7f4]" : "border-[#d6d5cf]",
          )}
        >
          <FileUp className="size-6 text-muted" strokeWidth={1.6} />
          <p className="text-heading">{file ? file.name : "Drop a CSV here"}</p>
          <p className="text-[13px] text-muted">{file ? `${(file.size / 1024).toFixed(1)} KB` : "or"}</p>
          <input ref={input} type="file" accept=".csv,text/csv" className="sr-only" onChange={(e) => pick(e.target.files?.[0])} />
          <Button type="button" variant="secondary" onClick={() => input.current?.click()}>{file ? "Choose a different file" : "Choose file"}</Button>
        </div>
        <p className="mt-3 text-[13px] text-muted">
          Columns, in this order: {COLUMNS.join(", ")}.{" "}
          <a href={templateHref} download="batch-template.csv" className="font-medium text-heading underline underline-offset-4">Download a template</a>
        </p>
        <div className="mt-6 flex items-center gap-3">
          <Button onClick={run} busy={busy} disabled={!file}>Score file</Button>
        </div>
        {error && <div className="mt-4"><ErrorNote>{error}</ErrorNote></div>}
      </Section>

      {result && (
        <Section n={2} title={`Batch ${result.batch_id}`}>
          <p>
            {result.scored} scored{result.rejected.length ? `, ${result.rejected.length} skipped` : ""}.{" "}
            {result.bands.low} low, {result.bands.medium} medium and {result.bands.high} high risk.
          </p>
          {result.rejected.length > 0 && (
            <div className="mt-6">
              <p className="mb-2 text-[13px] font-medium text-heading">Skipped rows. Fix these and upload them again.</p>
              <ul className="grid gap-1 text-[13px]">
                {result.rejected.slice(0, 50).map((r) => (
                  <li key={r.line} className="grid grid-cols-[70px_minmax(0,1fr)] gap-3 rounded-lg bg-[#f6e9e5] px-3 py-2 text-high">
                    <span className="tabular-nums">Line {r.line}</span>
                    <span>{String(r.field).replaceAll("_", " ")}: {r.error}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {result.items.length > 0 && (
            <ul className="mt-6 grid gap-1">
              {[...result.items].sort((a, b) => b.default_probability - a.default_probability).slice(0, 8).map((i) => (
                <li key={i.id}>
                  <Link to={`/applications/${i.id}`} className="-mx-3 flex items-center justify-between rounded-xl px-3 py-2 hover:bg-[#f7f7f4]">
                    <span className="font-medium text-heading">{i.reference}</span>
                    <span className="flex items-center gap-4"><span className="tabular-nums">{pct(i.default_probability)}</span><BandBadge band={i.risk_band} short /></span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
          <Link to={`/applications?q=${result.batch_id}&sort=riskiest`} className="mt-6 inline-block font-medium text-heading underline underline-offset-4">
            Review the whole batch, highest risk first
          </Link>
        </Section>
      )}
    </div>
  );
}
