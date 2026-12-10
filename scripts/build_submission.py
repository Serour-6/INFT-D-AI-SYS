"""Build the report and slides from the reviewed Markdown source."""
import re
from pathlib import Path

import fitz

DOCS = Path(__file__).resolve().parents[1] / "docs"
NAVY, BLUE, TEAL = (.07, .17, .29), (.12, .36, .58), (.03, .47, .47)
INK, MUTED, PALE = (.13, .19, .25), (.39, .46, .52), (.94, .97, .98)


def sections():
    source = (DOCS / "report-source.md").read_text(encoding="utf-8")
    result = []
    for block in re.split(r"(?=^## )", source, flags=re.M):
        lines = block.strip().splitlines()
        result.append((lines[0].lstrip("# "), "\n".join(lines[1:]).strip()))
    return result


def wrap(value, width, size=10, font="helv"):
    lines, line = [], ""
    for word in value.split():
        candidate = (line + " " + word).strip()
        if fitz.get_text_length(candidate, fontname=font, fontsize=size) > width and line:
            lines.append(line)
            line = word
        else:
            line = candidate
    return lines + ([line] if line else [])


def page(doc, title, tag, landscape=False):
    w, h = (792, 612) if landscape else (612, 792)
    p = doc.new_page(width=w, height=h)
    p.draw_rect(fitz.Rect(0, 0, w, 12), color=NAVY, fill=NAVY)
    p.insert_text((42, 49), title, fontsize=20 if landscape else 18, fontname="hebo", color=NAVY)
    p.insert_text((42, 70), tag.upper(), fontsize=8, fontname="hebo", color=TEAL)
    p.draw_line((42, 80), (w - 42, 80), color=(.77, .84, .88))
    p.insert_text((42, h - 23), "INFT 41000  |  Synthetic demonstration  |  9 Dec 2026", fontsize=8, color=MUTED)
    p.insert_text((w - 62, h - 23), str(len(doc)), fontsize=8, color=MUTED)
    return p


def para(p, text, y, x=42, width=528, size=10, leading=14, color=INK, bold=False, gap=9):
    text = text.replace("**", "").replace("`", "").replace("  ", " ")
    font = "hebo" if bold else "helv"
    for line in wrap(text, width, size, font):
        p.insert_text((x, y), line, fontsize=size, fontname=font, color=color)
        y += leading
    return y + gap


def label(p, text, y):
    return para(p, text.upper(), y, size=9, leading=12, color=BLUE, bold=True, gap=5)


def table(p, headers, rows, y, widths, size=9, row_h=35):
    x, total = 42, sum(widths)
    p.draw_rect(fitz.Rect(x, y, x + total, y + 27), color=NAVY, fill=NAVY)
    pos = x
    for heading, width in zip(headers, widths):
        p.insert_text((pos + 7, y + 18), heading, fontsize=8.2, fontname="hebo", color=(1, 1, 1))
        pos += width
    y += 27
    for idx, row in enumerate(rows):
        p.draw_rect(fitz.Rect(x, y, x + total, y + row_h), color=(.82, .88, .91), fill=PALE if idx % 2 == 0 else (1, 1, 1), width=.5)
        pos = x
        for cell, width in zip(row, widths):
            for j, line in enumerate(wrap(str(cell), width - 14, size)):
                if j * 11 + 16 > row_h:
                    raise ValueError(f"Table cell overflows: {cell}")
                p.insert_text((pos + 7, y + 16 + j * 11), line, fontsize=size, color=INK)
            pos += width
        y += row_h
    return y + 14


def card(p, body, y):
    first, rest = body.split("\n\n", 1)
    found = re.findall(r"\*\*([^*]+):\*\*\s*(.*?)(?=\s*\*\*[^*]+:\*\*|$)", first, flags=re.S)
    data = {k.lower(): v.strip() for k, v in found}
    for heading, key in [("Framework applied", "framework applied"), ("Facts", "facts"), ("Decision", "decision"), ("Evidence", "evidence"), ("Maturity", "maturity"), ("Changed since Assignment 3", "changed since assignment 3")]:
        value = data.get(key, data.get("changed", "") if key == "changed since assignment 3" else "")
        lines = wrap(value, 386, 8.5)
        height = max(24, 10 + 11 * len(lines))
        p.draw_rect(fitz.Rect(42, y, 570, y + height), color=(.82, .88, .91), fill=PALE, width=.5)
        p.insert_text((49, y + 15), heading, fontsize=8.2, fontname="hebo", color=BLUE)
        for j, line in enumerate(lines):
            p.insert_text((177, y + 15 + j * 11), line, fontsize=8.5, color=INK)
        y += height
    return y + 19, rest


def phase_page(doc, title, body, phase):
    p = page(doc, title, f"Phase {phase} | method, evidence, decision")
    y, rest = card(p, body, 97)
    if phase in (3, 7, 8):
        rest = rest.split("\n\n")[0]
    for chunk in rest.split("\n\n"):
        y = para(p, chunk, y)
    if phase == 1:
        y = label(p, "Course readiness scorecard (0-5)", y + 8)
        y = table(p, ["Dimension", "Score", "Evidence"], [("Data", "2", "Generated cohort; no real lineage"), ("Model", "2", "Synthetic holdout and manual drift"), ("Infrastructure", "2", "Local API; no deployed container"), ("Organizational", "1", "No named lender owner or on-call"), ("Risk", "2", "Threats logged; controls incomplete"), ("Cost", "2", "Estimate, no measured business value")], y, [112, 55, 361], row_h=37)
        y = para(p, "Average 1.83. An organizational 1 triggers the course rule for leadership conversation before launch. Classroom demo only.", y, size=10.5, leading=15)
    elif phase == 2:
        y = label(p, "Environment-fit decision", y + 8)
        y = table(p, ["Question", "Score", "Observed fact", "Pull"], [("Sensitivity", "3", "Governed real loans need controls", "Mixed"), ("Cost pattern", "5", "Intermittent scoring", "Cloud"), ("Operations", "5", "No 24/7 team", "Cloud"), ("Latency", "3", "Network call tolerable; unmeasured", "Mixed")], y, [105, 47, 254, 122], row_h=52)
        y = para(p, "Course rule: no data/latency score of 1; spread 2; average 4.0 >= 3.6 -> cloud target. Governance still gates real-data ingestion.", y, size=10, leading=14)
    elif phase == 4:
        y = label(p, "Deployment choices and rollback", y + 8)
        y = table(p, ["Choice", "Reason", "Evidence"], [("FastAPI + Uvicorn", "Small HTTP scoring surface", "app/main.py"), ("One container", "No orchestration need at demo load", "Dockerfile"), ("Pinned artifacts", "No startup retraining", "artifacts/model-v*.joblib"), ("v0 rollback", "Select prior version in seconds", "MODEL_VERSION + /health")], y, [145, 233, 150], row_h=46)
    elif phase == 5:
        y = label(p, "Four-layer threat model", y + 8)
        y = table(p, ["Layer", "Threat", "Mitigation or gate"], [("Data", "Applicant values leak in logs", "Log band, score, version only"), ("Model", "Artifact swap or corruption", "Digest check proposed for CI"), ("API", "Unauthorized scoring", "Optional configured API key"), ("Infrastructure", "Public endpoint or leaked key", "Private Cloud Run + Secret Manager proposed")], y, [100, 183, 245], row_h=52)
        y = para(p, "Implemented controls: Pydantic range validation and constant-time API-key comparison when a key is configured.", y)
    elif phase == 6:
        y = label(p, "Responsible AI gate", y + 8)
        y = table(p, ["Pillar", "Demo evidence", "Real-use gate"], [("Privacy", "Synthetic data; de-identified logs", "Approved data agreement"), ("Fairness", "Loan-term Brier gap 0.0062", "Protected-group audit"), ("Transparency", "Three signed contributions", "Review adverse-action reasons"), ("Governance", "Human review flag", "Named lender owner and sign-off")], y, [110, 205, 213], row_h=50)
        y = para(p, "The 0.05 loan-term threshold checks software behavior. Loan term is not a protected attribute and this result does not establish lending fairness.", y)
    elif phase == 9:
        y = label(p, "Integrated four-pillar review", y + 8)
        y = table(p, ["Pillar", "Largest gap", "Next action"], [("Governance", "No accountable lender approval", "Name owner; legal review"), ("Performance", "No cloud measurements", "Private sustained load test"), ("Sustainability", "No CI or team commit history", "Set CI and review flow"), ("Operations", "No on-call or alert route", "Assign responder; drill rollback")], y, [135, 205, 188], row_h=53)
    if y > 750:
        raise ValueError(f"Phase {phase} overflow: {y}")


def exhibit(doc, title, tag, intro, headers, rows, widths, row_h=35, notes=()):
    p = page(doc, title, tag)
    y = para(p, intro, 105, size=10.5, leading=15)
    y = table(p, headers, rows, y + 8, widths, row_h=row_h)
    for heading, content in notes:
        y = label(p, heading, y + 8)
        y = para(p, content, y)
    if y > 755:
        raise ValueError(f"Exhibit overflow: {title}: {y}")


def build_report():
    parts = sections()
    assert len(parts) == 12
    doc = fitz.open()
    p = page(doc, "Loan default risk review", "Final project report | Srujan and Mohamed Serour")
    y = para(p, "A reproducible synthetic-data decision-support prototype. Go for classroom demonstration; no-go for live lending.", 115, size=14, leading=22, width=490)
    y = label(p, "What the panel can verify", y + 17)
    for item in ["An HTTP score returns a probability, band, three linear contribution directions, model version, and human-review flag.", "Five automated tests pass. Bad schema fails loudly. A shifted batch triggers PSI. Version v0 loads for rollback.", "Real-data validity, cloud deployment, organizational approval, and protected-group fairness have not been established."]:
        y = para(p, item, y, x=58, width=485, size=11, leading=17, gap=16)
    y = label(p, "Evidence map", y + 8)
    table(p, ["Method", "Working evidence"], [("Architecture and deployment", "app/, Dockerfile, README"), ("Pipeline and model", "scripts/train.py, check_data.py, artifacts/"), ("Operations and review", "tests/, scripts/drift.py, docs/runbook.md"), ("Decision record", "docs/decision-log.md, report phases 1-10")], y, [200, 328], row_h=34)
    for phase in range(1, 10):
        title, body = parts[phase]
        phase_page(doc, title, body, phase)
        if phase == 2:
            exhibit(doc, "Service map and environment fit", "Phase 2 | demo-to-production mapping", "The local implementation stands in for proposed services. No GCP integration is claimed as running.", ["Demo component", "Production target", "Reason or gate"], [("Local API process", "Cloud Run, Toronto", "Managed request scaling"), ("Joblib artifacts", "Artifact Registry / controlled storage", "Version and restrict access"), ("Generated dataset", "Cloud Storage", "Governance before real data"), ("Stdout events", "Cloud Logging -> BigQuery", "De-identified audit trail"), ("API_KEY environment", "Secret Manager", "No key in repository"), ("Manual PSI command", "Cloud Scheduler + job", "Automate only after review")], [148, 190, 190], row_h=52, notes=[("Course decision rule", "Scores 3, 5, 5, 3: no hard-limit 1; spread 2; average 4.0. The Environment Fit Scorecard recommends cloud at 3.6 or above. Real-data governance remains a prerequisite; local p95 does not predict regional latency.")])
        if phase == 3:
            exhibit(doc, "Architecture and pipeline evidence", "Phase 3 | as designed and as built", "The implementation narrows the proposal to a testable local slice. Each row names a layer and its counterpart.", ["Layer", "As designed", "As built"], [("1. Interface", "Officer screen", "HTML form at /"), ("2. API", "FastAPI service", "POST /score; GET /health"), ("3. Features", "Application-time pipeline", "Eight-field Pydantic schema"), ("4. Model", "Logistic + LightGBM", "Versioned logistic regression"), ("5. Monitoring", "BigQuery + scheduled PSI", "Stdout, /metrics, manual PSI"), ("6. Platform", "Cloud Run Toronto", "Local Docker specification")], [100, 202, 226], row_h=47, notes=[("Five pipeline stages", "Generate synthetic rows; validate a CSV contract; split 4,800 training and 1,200 holdout rows; fit and evaluate v0/v1; package models and reference distribution."), ("Failure mode", "The bad CSV fixture exits 1 on wrong columns; the good fixture passes. This prevents an upstream extract change from silently shifting feature meanings.")])
            p = doc[-1]
            p.insert_text((42, 593), "AS-DESIGNED SIX-LAYER FLOW", fontsize=8.5, fontname="hebo", color=BLUE)
            p.insert_text((312, 593), "AS-BUILT SIX-LAYER FLOW", fontsize=8.5, fontname="hebo", color=BLUE)
            designed = ["Officer UI", "FastAPI", "Application-time features", "Logistic + LightGBM", "BigQuery + weekly PSI", "Cloud Run + GCP controls"]
            built = ["HTML form", "FastAPI + Pydantic", "Eight-field validator", "Logistic model v1", "Stdout + /metrics + PSI", "Local Docker specification"]
            for x, items in [(42, designed), (312, built)]:
                for j, item in enumerate(items):
                    top = 602 + j * 24
                    p.draw_rect(fitz.Rect(x, top, x + 258, top + 20), color=(.77, .84, .88), fill=PALE, width=.6)
                    p.insert_text((x + 8, top + 14), item, fontsize=9, color=INK)
        if phase == 7:
            exhibit(doc, "Measured performance and cost", "Phase 7 | local evidence and scenario", "Three local 100-request runs on one developer machine. These are demonstration measurements, not cloud capacity claims.", ["Clients", "p95 ms", "Errors", "req/s", "SLO"], [("1", "26.30", "0%", "62.33", "Pass"), ("5", "28.21", "0%", "409.96", "Pass"), ("20", "41.38", "0%", "479.10", "Pass")], [90, 100, 100, 120, 118], row_h=38, notes=[("SLIs and SLOs", "p95 response latency <500 ms and error rate <1% over at least 100 requests. All local runs pass. In-memory metrics reset on restart; cold starts were not measured."), ("Monthly scenario, USD", "Assume 0.1 active second per score, 1 vCPU, 0.5 GiB, and zero minimum instances. Before free tier: about $0.29 at 100,000 scores and $2.93 at 1,000,000. One minimum instance adds about $9.72 idle cost. Source: cloud.google.com/run/pricing, accessed 7 Dec 2026."), ("Capacity decision", "Start a private Cloud Run test at concurrency 20 and zero minimum instances; measure cold starts, p95, and spend before choosing a production limit.")])
        if phase == 8:
            exhibit(doc, "Debt and operations plan", "Phase 8 | prioritized repayment", "The operational gaps below keep the prototype at a local demonstration maturity level.", ["Dimension", "Observed gap", "Next action"], [("Dependencies", "Pinned packages; no update cadence", "Review versions and scan image"), ("Infrastructure", "No live Cloud Run revision", "Deploy a private test revision"), ("Monitoring", "Volatile metrics; manual PSI", "Route telemetry and schedule checks"), ("Process", "No accountable on-call owner", "Assign incident and approval roles")], [120, 205, 203], row_h=55, notes=[("Operations sequence", "CI tests and image digest -> private deployment -> de-identified metrics and alerts -> cloud rollback drill. PSI above 0.25 opens investigation; it never auto-promotes a model."), ("Incident rule", "Stop the demo if p95 exceeds 500 ms or errors exceed 1% in 100 requests. Check /health and /metrics, inspect stdout, restart with MODEL_VERSION=v0, verify version and a synthetic score, and record the incident.")])
    title, body = parts[10]
    p = page(doc, title, "Phase 10 | decision trail")
    y = 104
    for chunk in body.split("\n\n"):
        y = para(p, chunk, y, size=10.5, leading=15)
    y = label(p, "Selected design changes", y + 5)
    table(p, ["Proposal", "Build", "Reason"], [("LendingClub", "Synthetic cohort", "No source file or data approval"), ("LightGBM + SHAP", "Logistic + linear contributions", "Inspectability and time"), ("Cloud Run + BigQuery", "Local container + stdout", "No connected cloud project"), ("Weekly drift", "Manual PSI + injected shift", "Demonstrate trigger without scheduler")], y, [140, 184, 204], row_h=47)
    title, body = parts[11]
    p = page(doc, "Submission and evidence", "Verification boundary")
    y = 105
    for chunk in body.split("\n\n"):
        y = para(p, chunk, y, size=10.5, leading=15)
    y = label(p, "Final team actions", y + 15)
    for item in ["Compare the remaining provisional maturity levels with the lecture maturity tables.", "Have every member review the report, make authentic code and report contributions, and submit a peer evaluation.", "Run Docker and capture live demo evidence; submit report, repository, and slides at least 24 hours before the presentation slot."]:
        y = para(p, item, y, x=58, width=480, size=11, leading=17, gap=16)
    doc.save(DOCS / "final-report.pdf")


def slide(doc, title, tag, metric=None):
    p = page(doc, title, tag, landscape=True)
    if metric:
        p.draw_rect(fitz.Rect(573, 105, 748, 230), color=(.81, .88, .9), fill=PALE)
        p.insert_text((595, 160), metric[0], fontsize=34, fontname="hebo", color=TEAL)
        para(p, metric[1], 191, x=595, width=140, size=11, leading=15)
    return p


def build_slides():
    doc = fitz.open()
    p = slide(doc, "A loan risk system we can inspect", "Srujan and Mohamed Serour | INFT 41000")
    para(p, "A synthetic-data score, three contribution directions, and a human decision. Our result is a classroom-ready slice with a clear boundary before real lending.", 140, width=650, size=22, leading=31)
    p = slide(doc, "The decision is the point", "Readiness and project scope", ("2 / 5", "Provisional prototype maturity"))
    para(p, "A credit union officer needs support under time pressure. The working system gives a probability, band, reasons, and version; the officer remains responsible for the decision.", 135, width=500, size=17, leading=24)
    para(p, "No real applicant data, lender approval, or protected-group audit exists. Go for demonstration; no-go for live credit use.", 288, width=650, size=16, leading=23, color=BLUE)
    p = slide(doc, "Six layers, one working slice", "Architecture and environment")
    table(p, ["Interface", "API", "Features", "Model", "Signal", "Platform"], [["HTML form", "FastAPI", "8 validated", "Logistic v1", "PSI + metrics", "Local Docker"]], 134, [105, 93, 122, 99, 105, 88], size=8.5, row_h=70)
    para(p, "Production target: Cloud Run Toronto, managed secrets, logging, and controlled data storage. Those services have not been deployed in this submission.", 293, width=690, size=16, leading=23)
    p = slide(doc, "The pipeline fails loudly", "Data and model evidence", ("5 / 5", "Automated tests passing"))
    para(p, "Generate 6,000 synthetic rows -> validate schema -> train 4,800 -> hold out 1,200 -> package two model versions.", 142, width=500, size=17, leading=25)
    para(p, "Invalid CSV columns exit with an error. Holdout v1 AUC 0.7355 and Brier 0.1287 describe only the generated outcome.", 285, width=670, size=16, leading=23)
    p = slide(doc, "Latency stayed below the demo SLO", "Local load test | 100 requests per run")
    table(p, ["Concurrent clients", "p95 latency", "Error rate", "Throughput"], [("1", "26.30 ms", "0%", "62.33 req/s"), ("5", "28.21 ms", "0%", "409.96 req/s"), ("20", "41.38 ms", "0%", "479.10 req/s")], 137, [160, 150, 130, 172], size=11, row_h=53)
    para(p, "Demo target: p95 <500 ms and errors <1%. Cloud cold starts and sustained capacity remain unmeasured.", 390, width=690, size=15, leading=22)
    p = slide(doc, "Monitoring and rollback are visible", "Operations evidence", ("6.9878", "Injected DTI PSI"))
    para(p, "An injected debt-to-income shift crosses the 0.25 PSI threshold. /metrics exposes request count, p95, and errors. MODEL_VERSION=v0 selects the earlier artifact.", 138, width=500, size=17, leading=25)
    para(p, "This is a local rollback drill. The cloud revision drill remains a next step.", 318, width=650, size=16, leading=23)
    p = slide(doc, "What changed from the proposal", "Decision trail")
    table(p, ["Planned", "Built", "Why"], [("LendingClub 2015 holdout", "Synthetic fixed holdout", "No authorized source file"), ("LightGBM and SHAP", "Logistic contributions", "Explainable working slice"), ("Cloud Run and BigQuery", "Local service and stdout", "No connected GCP project")], 136, [215, 212, 185], size=10.5, row_h=67)
    para(p, "The decision log records 14 build decisions and points to repository evidence; it does not claim historical team commits.", 431, width=680, size=14, leading=20)
    p = slide(doc, "Live demonstration", "Run order")
    y = 133
    for item in ["1  Open the officer screen and submit the synthetic example.", "2  Show score, reasons, model version, and /metrics.", "3  Reject a bad CSV; run pytest.", "4  Inject drift; switch to v0 and verify /health."]:
        y = para(p, item, y, width=670, size=18, leading=26, gap=26)
    p = slide(doc, "Go for demo. No-go for live lending.", "Integrated review and next gate")
    para(p, "The next credible step is a private cloud test with a named owner, representative approved data, protected-group review, and a measured rollback drill.", 143, width=690, size=22, leading=31)
    para(p, "The model's synthetic AUC is not evidence of real-world credit validity.", 331, width=660, size=17, leading=24, color=BLUE)
    doc.save(DOCS / "presentation-slides.pdf")


if __name__ == "__main__":
    build_report()
    build_slides()
