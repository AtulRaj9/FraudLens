# FraudLens

## Results on the held-out test set

A random forest identified **54 of 75 fraud cases** with **5 false positives** in the chronological test split. Precision was 91.5% and recall was 72%. [Compare the seven configurations](reports/comparison.csv). Training data and trained weights are excluded. Setup downloads the benchmark and rebuilds the model.

## India workspace

The opening view uses [Lok Sabha question 85, Annexure I](https://sansad.in/getFile/lsapps/loksabhaquestions/annex/189/AU85_UNXANq.pdf?source=lsapps#page=2), published 21 December 2026. The local assets/upi_india.csv holds the reported RBI totals. April through November 2026 is displayed separately. Year-on-year changes use complete financial years only. The approximate INR average equals crore divided by lakh times 100.

Use Payment review for individual or CSV checks. A payment is flagged when it reaches the user-defined limit or combines a new payee with an unfamiliar device. The blank template takes amount_inr, new_payee and unusual_device in that order. The latter two are 0 or 1. These rules are illustrative. No Indian training labels or predictive performance are implied.

## Research workspace

Choose Research in the workspace selector to access the six original card analysis pages. The model, test results, notebook and PDF refer exclusively to that benchmark.

A local fraud-review dashboard for a historical card dataset. The central question is how much confirmed fraud a classifier can find while limiting false alerts. The project compares seven configurations, stores review records in SQLite and supports replay and CSV scoring.

**Build status** — See [PROJECT_STATUS.md](PROJECT_STATUS.md) for what has run on this computer. No benchmark numbers are embedded in the dashboard.

## Windows quick start

Use 64-bit Python 3.13, Git and an internet connection for initial installation. From PowerShell in this folder run

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
```

Setup creates or reuses .venv, installs dependencies, obtains and validates data, trains, tests, executes the notebook, writes the report and starts Streamlit at http://localhost:8501. Subsequent launches use only local artifacts.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\run.ps1
```

## Manual operation

Stop Streamlit before rebuilding. Run commands from the project root. A locally obtained original creditcard.csv can be placed in data/raw before training. A cached file is validated and preserved. Use only locally generated Joblib files.

```powershell
py -3.13 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements.txt
& $python -m src.train
& $python -m src.train --rebuild
& $python -m pytest -q
& $python -m nbconvert --execute --to notebook --inplace notebooks/analysis.ipynb --ExecutePreprocessor.timeout=300
& $python -m src.report
& $python -m streamlit run app/main.py --server.address localhost
```

The training command also rebuilds SQLite. Use --rebuild alone to restore the current snapshot from the unchanged raw cache, metrics and predictions. Every new training run replaces the previous comparison. Archive outputs separately before retraining if needed. Run `.\.venv\Scripts\python.exe scripts/browser_check.py` in another terminal with the server running and Edge installed to capture screenshots.

## Design

```mermaid
flowchart TD
  A[OpenML or mirror] --> B[Validated CSV]
  B --> C[Chronological split]
  C --> D[Train candidates]
  D --> E[Validation selection]
  E --> F[Frozen pipeline]
  F --> G[Test scores]
  B --> H[(SQLite)]
  G --> H
  H --> I[Streamlit]
  F --> I
  B --> J[EDA notebook]
```

```mermaid
erDiagram
  transactions ||--o{ predictions : receives
  runs ||--o{ predictions : produces
  runs ||--|{ metrics : measures
  predictions ||--o| flagged : triggers
  transactions {
    int id PK
    real Time
    real Amount
    int Class
  }
  runs {
    text run_id PK
    real threshold
  }
  metrics {
    text run_id PK,FK
    text split PK
    real f1
  }
  predictions {
    text run_id PK,FK
    int id PK,FK
    real score
  }
  flagged {
    text run_id PK,FK
    int id PK,FK
  }
```

## SQL reference

Run queries against database/fraudlens.db. The review view joins predictions to actual labels. Training and validation records have no persisted review score.

| Script in database/ | Purpose |
|---|---|
| schema.sql | Tables, indexes, review view |
| ingest.sql | Bind source ID followed by the 31 fields, ignoring repeated IDs |
| fraud_rate.sql | Full-history prevalence and value |
| amounts.sql | Amount summaries per observed class |
| distribution.sql | Hourly volume and confirmed cases |
| risk.sql | Counts and value by risk, bind selected run ID |
| high.sql | Latest alerts, bind selected run ID |
| comparison.sql | All validation runs and one test result |

## Evidence and presentation

Read [methodology and attribution](METHOD.md). After a successful build, inspect notebooks/analysis.ipynb, reports/comparison.csv, reports/features.csv, reports/statistics.csv, reports/correlation.csv, reports/environment.txt and reports/FraudLens.pdf. models/current.json identifies the winner, threshold, inputs and split counts. The curves are thinned for plotting only. Held-out predictions are in data/processed/held_out.csv.

For a demo, compare the historical rate with held-out alerts, inspect one alert, export the sample input, upload it in Predict Transaction and change the validation cutoff in Model Performance. Keep the test result fixed. Never publish the dataset or an executed notebook with source rows.
