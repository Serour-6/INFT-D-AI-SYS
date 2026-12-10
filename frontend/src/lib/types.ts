export type Role = "officer" | "admin";
export type Band = "low" | "medium" | "high";
export type Status = "pending" | "approved" | "declined" | "referred";
export type Decision = "approved" | "declined" | "referred";

export interface User {
  id: number;
  email: string;
  name: string;
  role: Role;
  active: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface FieldSpec {
  name: FeatureName;
  label: string;
  unit: string;
  help: string;
  min: number;
  max: number;
  integer: boolean;
}

export type FeatureName =
  | "annual_income" | "loan_amount" | "interest_rate" | "term_months"
  | "debt_to_income" | "credit_history_years" | "delinquencies_2y" | "revolving_utilization";

export type Features = Record<FeatureName, number>;

export interface AppConfig {
  demo_mode: boolean;
  demo_accounts: { email: string; password: string; role: Role }[];
  model_version: string;
  fields: FieldSpec[];
  band_thresholds: { medium: number; high: number };
}

export interface Reason { feature: FeatureName; direction: "raises risk" | "lowers risk" }

export interface DecisionRecord {
  id: number;
  decision: Decision;
  rationale: string;
  created_at: string;
  decided_by_name: string;
  decided_by_email: string;
}

export interface Application extends Features {
  id: number;
  reference: string;
  default_probability: number;
  risk_band: Band;
  reasons: Reason[];
  model_version: string;
  status: Status;
  source: "single" | "batch";
  batch_id: string | null;
  created_by: number | null;
  created_at: string;
  human_review_required: true;
  decisions?: DecisionRecord[];
  created_by_name?: string | null;
  saved?: boolean;
}
