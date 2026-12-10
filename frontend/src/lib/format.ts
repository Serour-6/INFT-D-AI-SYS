import type { Band, Decision, FeatureName, Status } from "./types";

export const pct = (p: number, digits = 1) => `${(p * 100).toFixed(digits)}%`;

export const money = (n: number) =>
  new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD", maximumFractionDigits: 0 }).format(n);

export const num = (n: number) => new Intl.NumberFormat("en-CA").format(n);

export function date(iso: string, withTime = false) {
  const d = new Date(iso);
  return d.toLocaleDateString("en-CA", {
    month: "short", day: "numeric", year: d.getFullYear() === new Date().getFullYear() ? undefined : "numeric",
    ...(withTime ? { hour: "numeric", minute: "2-digit" } : {}),
  });
}

export function relative(iso: string) {
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  if (s < 86400 * 7) return `${Math.floor(s / 86400)} d ago`;
  return date(iso);
}

export const bandLabel: Record<Band, string> = { low: "Low risk", medium: "Medium risk", high: "High risk" };
export const statusLabel: Record<Status, string> = { pending: "Awaiting review", approved: "Approved", declined: "Declined", referred: "Referred" };
export const decisionVerb: Record<Decision, string> = { approved: "Approve", declined: "Decline", referred: "Refer" };

export const featureLabel: Record<FeatureName, string> = {
  annual_income: "Annual income",
  loan_amount: "Loan amount",
  interest_rate: "Interest rate",
  term_months: "Term",
  debt_to_income: "Debt-to-income",
  credit_history_years: "Credit history",
  delinquencies_2y: "Delinquencies",
  revolving_utilization: "Revolving utilization",
};

export function featureValue(name: FeatureName, v: number) {
  switch (name) {
    case "annual_income":
    case "loan_amount": return money(v);
    case "interest_rate":
    case "debt_to_income":
    case "revolving_utilization": return `${v}%`;
    case "term_months": return `${v} months`;
    case "credit_history_years": return `${v} ${v === 1 ? "year" : "years"}`;
    case "delinquencies_2y": return v === 0 ? "None in 2 years" : `${v} in 2 years`;
  }
}

export const SAMPLE: Record<FeatureName, number> = {
  annual_income: 70000, loan_amount: 15000, interest_rate: 12, term_months: 36,
  debt_to_income: 20, credit_history_years: 10, delinquencies_2y: 0, revolving_utilization: 35,
};
