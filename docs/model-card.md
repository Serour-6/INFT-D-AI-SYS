# Synthetic Loan Risk Model Card

Version: v1 (v0 retained for rollback). Date: 2026-12-07. Owner for this repository: project team; a named accountable credit-union owner has not signed off.

Intended use: demonstrate an officer decision-support workflow using artificial applications. Prohibited use: real credit decisions, adverse-action notices, member data, or automated approval and denial.

Training data: 6,000 deterministic synthetic rows with eight application-time numeric fields; 4,800 train and 1,200 holdout. The outcome is generated from a known probabilistic equation. No LendingClub records are used. This makes the evaluation a software demonstration, not evidence of real-world predictive validity.

Model: StandardScaler plus logistic regression. Holdout v1 AUC 0.7355 and Brier 0.1287; default rate 0.175. v0 AUC 0.7355 and Brier 0.1288. A random fixed split is a stand-in; no true out-of-time validation is claimed. Three explanations are the largest standardized linear contributions relative to training means. They do not imply causality and cannot serve as legally sufficient reasons.

Fairness: protected attributes are absent, so protected-group outcome fairness cannot be assessed. A non-protected loan-term check on the synthetic holdout found Brier 0.1255 for 36-month loans (n=576) and 0.1317 for 60-month loans (n=624), a 0.0062 gap below a demonstration threshold of 0.05. This is a software check, not evidence of lending fairness. Before real use, obtain authorized protected-attribute access for an independent audit, set acceptable gaps with legal/compliance owners, test on representative time-separated data, and document sign-off.

Privacy: generated data only; prediction logs exclude feature values and applicant identifiers. API key is optional for local runs and required when configured. In-memory metrics reset on restart.

Monitoring: PSI threshold 0.25 on input features. Injecting a +25 debt-to-income shift produces PSI 6.9878 and an alert; the unshifted sample did not alert. There is no scheduled production job or outcome monitoring.
