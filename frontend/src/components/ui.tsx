import { AnimatePresence, motion } from "motion/react";
import { createContext, useCallback, useContext, useId, useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { cn } from "../lib/cn";
import { bandLabel, statusLabel } from "../lib/format";
import type { Band, Status } from "../lib/types";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "ghost" | "danger"; busy?: boolean };

export function Button({ variant = "primary", busy, className, children, disabled, ...rest }: ButtonProps) {
  return (
    <button
      {...rest}
      disabled={disabled || busy}
      className={cn(
        "inline-flex h-10 items-center justify-center gap-2 rounded-full px-5 text-[14px] font-medium whitespace-nowrap transition-[background,color,box-shadow,transform] duration-140 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50",
        variant === "primary" && "bg-black text-white shadow-[0_0_0_1px_#ffffff1f,0_6px_20px_#00000030] hover:bg-[#262626]",
        variant === "secondary" && "bg-[#f1f0ec] text-heading hover:bg-[#e8e7e2]",
        variant === "ghost" && "px-3 text-muted hover:bg-[#f1f0ec] hover:text-heading",
        variant === "danger" && "bg-[#f6e9e5] text-high hover:bg-[#f0dcd5]",
        className,
      )}
    >
      {busy && <Spinner className="size-4" />}
      {children}
    </button>
  );
}

export function Spinner({ className }: { className?: string }) {
  return <span className={cn("inline-block size-5 animate-spin rounded-full border-2 border-current border-r-transparent opacity-70", className)} aria-hidden="true" />;
}

/** Numbered section with the number hanging in the left gutter, as in the reference. */
export function Section({ n, title, children, aside, className, wide }: {
  n?: number; title: ReactNode; children: ReactNode; aside?: ReactNode; className?: string; wide?: boolean;
}) {
  return (
    <section className={cn("mx-auto w-full", wide ? "max-w-wide" : "max-w-content", className)}>
      <div className="relative mb-4 flex items-baseline justify-between gap-4">
        <h2 className="text-[15px] font-medium leading-6 text-heading">
          {n !== undefined && (
            <span className="absolute top-0 right-[calc(100%+12px)] w-4 text-right font-normal text-muted tabular-nums compact:static compact:mr-2 compact:inline-block compact:text-left">
              {n}
            </span>
          )}
          {title}
        </h2>
        {aside}
      </div>
      {children}
    </section>
  );
}

export function PageHeader({ title, children, back, wide }: { title: string; children?: ReactNode; back?: { to: string; label: string }; wide?: boolean }) {
  return (
    <header className={cn("mx-auto w-full", wide ? "max-w-wide" : "max-w-content")}>
      {back && (
        <Link to={back.to} className="mb-5 inline-block text-[13px] text-muted hover:text-heading">
          <span aria-hidden="true">‹ </span>{back.label}
        </Link>
      )}
      <h1 className="text-[22px] leading-8 font-medium tracking-[-0.015em] text-heading">{title}</h1>
      {children && <div className="mt-2 text-muted text-balance">{children}</div>}
    </header>
  );
}

/** Two-column definition list: label column, value column. */
export function Dl({ rows, labelWidth = 120 }: { rows: [ReactNode, ReactNode][]; labelWidth?: number }) {
  return (
    <dl className="grid gap-3">
      {rows.map(([k, v], i) => (
        <div key={i} className="grid gap-[18px] sm:gap-[35px]" style={{ gridTemplateColumns: `${labelWidth}px minmax(0,1fr)` }}>
          <dt className="text-muted">{k}</dt>
          <dd className="min-w-0 text-heading">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

const bandDot: Record<Band, string> = { low: "bg-low", medium: "bg-medium", high: "bg-high" };
const bandText: Record<Band, string> = { low: "text-low", medium: "text-medium", high: "text-high" };

export function BandBadge({ band, short }: { band: Band; short?: boolean }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 whitespace-nowrap text-[13px] font-medium", bandText[band])}>
      <span className={cn("size-2 rounded-full", bandDot[band])} aria-hidden="true" />
      {short ? band[0].toUpperCase() + band.slice(1) : bandLabel[band]}
    </span>
  );
}

const statusStyle: Record<Status, string> = {
  pending: "bg-[#f1f0ec] text-heading",
  approved: "bg-[#e9f0ea] text-low",
  declined: "bg-[#f6e9e5] text-high",
  referred: "bg-[#f5eedf] text-medium",
};

export function StatusBadge({ status }: { status: Status }) {
  return <span className={cn("inline-flex h-6 items-center rounded-full px-2.5 text-[12px] font-medium whitespace-nowrap", statusStyle[status])}>{statusLabel[status]}</span>;
}

export function Field({ label, hint, error, children, className }: {
  label: string; hint?: ReactNode; error?: string | null; children: (id: string, describedBy?: string) => ReactNode; className?: string;
}) {
  const id = useId();
  const hintId = `${id}-hint`;
  return (
    <div className={cn("grid gap-1.5", className)}>
      <label htmlFor={id} className="text-[13px] font-medium text-heading">{label}</label>
      {children(id, hint || error ? hintId : undefined)}
      {(error || hint) && <p id={hintId} className={cn("text-[12px] leading-5", error ? "text-high" : "text-muted")}>{error || hint}</p>}
    </div>
  );
}

export function Segmented<T extends string>({ value, onChange, options, label }: {
  value: T; onChange: (v: T) => void; options: { value: T; label: string }[]; label: string;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex w-fit rounded-full bg-[#f1f0ec] p-1">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          onClick={() => onChange(o.value)}
          className={cn(
            "relative h-8 rounded-full px-3.5 text-[13px] font-medium whitespace-nowrap transition-colors",
            value === o.value ? "text-heading" : "text-muted hover:text-heading",
          )}
        >
          {value === o.value && (
            <motion.span layoutId={`seg-${label}`} className="absolute inset-0 rounded-full bg-white shadow-[0_1px_3px_#0000001a]" transition={{ duration: 0.25, ease: [0.2, 0.75, 0.2, 1] }} />
          )}
          <span className="relative">{o.label}</span>
        </button>
      ))}
    </div>
  );
}

export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="rounded-2xl border border-dashed border-[#dcdbd5] px-6 py-10 text-center">
      <p className="font-medium text-heading">{title}</p>
      {children && <p className="mx-auto mt-1 max-w-[340px] text-muted">{children}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function ErrorNote({ children }: { children: ReactNode }) {
  return <p role="alert" className="rounded-xl bg-[#f6e9e5] px-4 py-3 text-[14px] text-high">{children}</p>;
}

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-3 py-16 text-muted" role="status">
      <Spinner /> {label}
    </div>
  );
}

export function Pager({ total, limit, offset, onChange }: { total: number; limit: number; offset: number; onChange: (o: number) => void }) {
  if (total <= limit) return null;
  const page = Math.floor(offset / limit) + 1;
  const pages = Math.ceil(total / limit);
  return (
    <nav className="mt-6 flex items-center justify-between text-[13px] text-muted" aria-label="Pages">
      <span className="tabular-nums">Page {page} of {pages}</span>
      <div className="flex gap-2">
        <Button variant="secondary" className="h-8 px-3.5 text-[13px]" disabled={page === 1} onClick={() => onChange(offset - limit)}>Previous</Button>
        <Button variant="secondary" className="h-8 px-3.5 text-[13px]" disabled={page === pages} onClick={() => onChange(offset + limit)}>Next</Button>
      </div>
    </nav>
  );
}

// ---------- Toasts ----------

type Toast = { id: number; text: string; tone: "default" | "error" };
const ToastContext = createContext<(text: string, tone?: Toast["tone"]) => void>(() => undefined);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const push = useCallback((text: string, tone: Toast["tone"] = "default") => {
    const id = Date.now() + Math.random();
    setToasts((t) => [...t, { id, text, tone }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4200);
  }, []);
  return (
    <ToastContext.Provider value={push}>
      {children}
      <div className="pointer-events-none fixed inset-x-0 top-5 z-50 flex flex-col items-center gap-2" aria-live="polite">
        <AnimatePresence>
          {toasts.map((t) => (
            <motion.div
              key={t.id}
              initial={{ opacity: 0, y: -8, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -8 }}
              className={cn(
                "rounded-full bg-black px-4 py-2 text-[13px] text-white shadow-[0_0_0_1px_#ffffff1f,0_6px_20px_#00000040]",
                t.tone === "error" && "bg-high",
              )}
            >
              {t.text}
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </ToastContext.Provider>
  );
}

export const useToast = () => useContext(ToastContext);
