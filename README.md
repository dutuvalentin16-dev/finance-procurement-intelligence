# Finance & Procurement Intelligence 2.0

A reproducible finance analytics system for synthetic invoices, purchase orders,
suppliers and budgets across three fictional brands.

[Demo](https://dutuvalentin16-dev.github.io/finance-procurement-intelligence/) ·
[CI/CD](https://github.com/dutuvalentin16-dev/finance-procurement-intelligence/actions)

[Open the interactive dashboard](https://dutuvalentin16-dev.github.io/finance-procurement-intelligence/)

Current desktop/mobile screenshots are produced by the browser acceptance workflow.

## Architecture and stack

```mermaid
flowchart LR
    A[Synthetic CSV sources] --> B[SQLite reference warehouse]
    B --> C[Financial controls and reconciliation]
    C --> D[JSON and HTML snapshot]
    D --> E[GitHub Pages dashboard]
    A --> F[dbt seeds in DuckDB]
    F --> G[Staging, dimensions and facts]
    G --> H[dbt tests]
    H --> I[Cross-engine reconciliation]
    D --> I
    J[Dagster assets] --> A
    J --> B
    J --> D
```

- Python 3.11, SQLite and integer-cent monetary calculations in the reference pipeline.
- dbt with DuckDB: 4 seeds, 5 staging views, 6 dimension/fact tables and 22 data tests.
- Dagster: three dependent assets generate sources, load SQLite and publish a reconciled snapshot.
- HTML, CSS and JavaScript dashboard with inline SVG icons and responsive navigation.
- GitHub Actions validates both engines and Dagster before publishing to GitHub Pages.

Dagster orchestrates the reference pipeline; dbt runs separately in the verification
workflow. Snowflake and live ERP integrations are not implemented. An optional ECB reference API connector is separate from the synthetic warehouse.

## Data pipeline

`src/fpi/generate.py` creates deterministic synthetic CSVs with seed 26. The pipeline
copies them into dbt seeds, loads SQLite, calculates controls, reconciles totals and
renders `docs/index.html` with embedded data plus `docs/snapshot.json`.

The default dataset contains **426 invoices**, **EUR 3,096,412.13 total spend** and
**10 control alerts**. These are synthetic dataset results, not business outcomes.
Supplier names, brands, dates and amounts are fictional. FX rates are fixed
illustrative constants; no live exchange rates or financial services are used.

## Financial reconciliation

`python -m src.fpi.verify` requires a complete successful dbt build and verifies:

- Each dbt invoice amount and primary control outcome against the reference snapshot.
- Equal spend across invoice, budget, supplier and quality marts.
- Exact brand × month × category budget and actual values across both engines.
- Invoice count, alert count, total budget and spend KPIs.
- Exact agreement between the embedded HTML data and JSON snapshot.

Reference amounts use integer cents; dbt uses decimal monetary values and rounds
EUR conversion per invoice. The invoice-to-budget dbt reconciliation also runs as a
SQL data test. The [model architecture](ARCHITECTURE.md) describes model grains.

## Data quality

Checks cover key uniqueness, required fields, relationships, supported invoice
statuses, missing purchase orders, PO supplier/brand mismatch, invoice amounts over
110% of PO value and duplicate business events. Each invoice receives one primary
control outcome. Intentionally invalid synthetic scenarios remain visible as alerts;
they are not silently removed from spend.

## Local setup

Use Python **3.11** and run from the repository root:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
# Windows: .venv\Scripts\Activate.ps1
pip install -r requirements-lock.txt
cp analytics/profiles.example.yml analytics/profiles.yml
python -m src.fpi.pipeline
dbt build --project-dir analytics --profiles-dir analytics
python -m orchestration.definitions
python -m src.fpi.verify
python -m http.server 8000 --directory docs
```

Open `http://localhost:8000`. For Dagster's local interface:

```bash
dagster dev -f orchestration/definitions.py
```

The SQLite/static pipeline alone uses the Python standard library. The full
verification requires the pinned dbt, DuckDB and Dagster dependencies.

## Testing and deployment

```bash
python -m unittest discover -s tests -v
dbt build --project-dir analytics --profiles-dir analytics
python -m orchestration.definitions
python -m src.fpi.verify
```

The Python tests cover source determinism, financial reconciliation, warehouse
integrity and control scenarios. CI runs these tests, dbt, all three Dagster assets,
cross-engine reconciliation and a generated-output drift check. Deployment uses a
separate job that requires validation success. Pull requests validate without
publishing. GitHub Pages is configured to use GitHub Actions.

## Dashboard

Enterprise light/dark theme, responsive dark sidebar, Inter and JetBrains Mono.
Seven views cover overview, invoices, suppliers, PO controls, budgets, data quality
and metric contracts. Brand and period filters apply consistently to all scoped KPIs,
charts and breakdowns. Complete-month reporting excludes the last observed month
and aligns spend to the same budget months; full dataset mode uses the full-year budget.
Invoice search, status/control filters, sorting, pagination and CSV export work on the
read-only snapshot. Supplier concentration, unpaid invoice value, PO reference coverage
and budget variance are explicitly defined. Eight browser checks validate the global
snapshot. No user upload or browser mutation is supported.

The public renderer rejects noncanonical snapshots by independently regenerating the
deterministic fixture. CI validates dbt, SQLite and Dagster, checks generated-output
drift, and runs Chromium at desktop/mobile sizes before deployment.

## Incremental invoice ingestion (local only)

Initialize the warehouse with the documented pipeline command. Then apply a CSV
with the same headers as the synthetic invoices fixture to a disposable local copy:

```bash
python -m src.fpi.incremental --db data/warehouse.sqlite --batch data/raw/invoices.csv --batch-id demo-001
```

The invoice-only UPSERT uses a transaction, validates input and foreign keys,
reconciles totals before commit, and records the batch checksum and row count.
Replaying the same batch ID/content is a no-op; reusing the ID with different
content is rejected. Dimensions, purchase orders and budgets are unchanged.
This local operation never updates the public snapshot or the dbt seeds.
Use synthetic data only in the repository.

## Optional official reference API

```bash
python -m src.fpi.ecb_reference --start 2026-01-01 --end 2026-03-31
```

The ECB connector requests public RON/EUR reference observations, validates the
response and writes an ignored local cache. It is not used to convert the fictional
invoice amounts. Offline parsing tests are included; live access is optional.
[ECB API documentation](https://data.ecb.europa.eu/help/api/data-examples).

## Technical limitations

- The public application is a static reporting snapshot, not a live database service.
- Public snapshot and dbt rebuild fully; incremental invoice ingestion is local-only. No live ERP connector or scheduler.
- Invoices cover January–November; complete-month mode aligns January–October spend and budgets. Full mode uses the full-year budget.
- Fixed FX and simplified controls are demonstrations, not accounting certification.
- One primary finding per invoice; no persisted multi-finding audit trail.
- No invoice editing or upload in the public dashboard; it is a verified read-only snapshot.
- Google Fonts is optional; the interface falls back to system fonts if unavailable.
