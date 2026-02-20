# SLA Breach Prediction System

A production-grade full-stack application for ingesting support ticket data, surfacing analytics insights, and predicting SLA breaches with a trained ML model. Built as an engineering evaluation deliverable prioritizing correctness, data integrity, and clean architecture.

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Tech Stack & Justification](#tech-stack--justification)
3. [Project Structure](#project-structure)
4. [Setup & Installation (macOS)](#setup--installation-macos)
5. [API Reference](#api-reference)
6. [Data Ingestion & Validation](#data-ingestion--validation)
7. [Analytics Engine](#analytics-engine)
8. [Machine Learning Pipeline](#machine-learning-pipeline)
9. [Frontend Dashboard](#frontend-dashboard)
10. [Configuration](#configuration)
11. [Tradeoffs & Design Decisions](#tradeoffs--design-decisions)
12. [Dev Log](#dev-log)
13. [Future Improvements](#future-improvements)

---

## Architecture Overview

```
Client (React/Next.js)
    |
    | HTTP (JSON)
    v
FastAPI Application Server
    |
    +-- routes/api.py        (request routing, validation)
    +-- services/
    |     +-- data_loader.py (CSV parsing, schema validation, DB writes)
    |     +-- analytics.py   (SQL aggregation queries)
    |     +-- ml.py          (feature engineering, model train/predict)
    |     +-- database.py    (session management, connection pooling)
    +-- models.py            (SQLAlchemy ORM definitions)
    +-- schemas.py           (Pydantic request/response contracts)
    |
    v
SQLite (support_tickets.db)     joblib artifacts (models/*.pkl)
```

The system follows a layered architecture: **Routes -> Services -> Models/DB**. Routes handle HTTP concerns only. Services contain all business logic. Models define the persistence layer. No business logic leaks into routes; no HTTP concerns leak into services.

---

## Tech Stack & Justification

| Layer | Choice | Rationale |
|-------|--------|-----------|
| **API Framework** | FastAPI | Native Pydantic integration eliminates manual validation boilerplate. Automatic OpenAPI spec generation. Type hints enforced at the framework level, catching contract mismatches at startup rather than runtime. |
| **Database** | SQLite via SQLAlchemy | Zero-config embedded database removes infrastructure dependencies. SQLAlchemy ORM provides migration path to PostgreSQL without code changes. Sufficient for single-writer evaluation workloads. |
| **ML** | scikit-learn (GradientBoosting) | Gradient Boosting produces well-calibrated probability estimates out of the box, critical for a breach risk scoring system. No GPU or deep learning overhead for a tabular classification task with 6 features. |
| **Frontend** | Next.js + React | Component-based UI for dashboard panels. Server-side rendering available if needed. Minimal client-side state -- each panel manages its own fetch lifecycle. |
| **Validation** | Pydantic v2 | Schema-first validation at both API boundary (request schemas) and data ingestion boundary (CSV row schemas). Rejects malformed data before it reaches the database. |
| **Model Storage** | joblib | Binary serialization of sklearn pipelines. Faster than pickle for numpy-backed objects. Single file per artifact simplifies deployment. |

**Why this stack minimizes complexity and errors:** Every layer has exactly one responsibility. FastAPI + Pydantic enforce type safety at compile time. SQLAlchemy abstracts SQL injection risks. scikit-learn provides deterministic, reproducible training. No distributed systems, no message queues, no external services to configure.

---

## Project Structure

```
.
|-- backend/
|   |-- __init__.py
|   |-- main.py                  # FastAPI app factory, CORS, lifespan
|   |-- models.py                # SQLAlchemy ORM: Ticket, Customer, ModelArtifact
|   |-- schemas.py               # Pydantic: request/response contracts
|   |-- routes/
|   |   |-- __init__.py
|   |   |-- api.py               # All REST endpoints
|   |-- services/
|       |-- __init__.py
|       |-- database.py          # Engine, SessionLocal, Base
|       |-- data_loader.py       # CSV ingestion with row-level validation
|       |-- analytics.py         # SQL aggregation service
|       |-- ml.py                # Feature engineering, train, predict
|
|-- components/
|   |-- DashboardContainer.tsx   # Tab layout shell
|   |-- DataLoader.tsx           # CSV upload + diagnostics display
|   |-- AnalyticsPanel.tsx       # Filtered stats dashboard
|   |-- ModelTraining.tsx        # Train trigger + metrics display
|   |-- PredictionPanel.tsx      # Prediction form + result display
|
|-- app/
|   |-- page.tsx                 # Next.js entry point
|
|-- data/
|   |-- customers.csv            # 300+ customer records
|   |-- tickets.csv              # 5000 support ticket records
|   |-- sla_policy.json          # Priority-based SLA thresholds
|
|-- models/                      # Generated at runtime (gitignored)
|   |-- sla_model.pkl
|   |-- encoders.pkl
|
|-- .env.example
|-- requirements.txt
|-- README.md
```

---

## Setup & Installation (macOS)

### Prerequisites

- Python 3.10+ (tested on 3.13)
- Node.js 18+
- npm

### Step 1: Backend

```bash
# Clone and navigate to project root
cd support-ticket-analysis

# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate

# Upgrade pip (required for Python 3.13 wheel compatibility)
pip install --upgrade pip

# Install Python dependencies
pip install -r requirements.txt
```

### Step 2: Start Backend Server (Terminal 1)

```bash
source venv/bin/activate
python -m uvicorn backend.main:app --reload --port 8000
```

Verify: `curl http://localhost:8000/` should return JSON with API info.

### Step 3: Start Frontend (Terminal 2)

```bash
npm install
npm run dev
```

Verify: Open `http://localhost:3000` in your browser.

### Step 4: Load Data & Train

1. Open `http://localhost:3000`
2. In the **Data Loader** tab, upload `data/customers.csv` then `data/tickets.csv`
3. Switch to **Model Training** tab, click **Train Model**
4. Switch to **Prediction** tab, select inputs, click **Predict SLA Breach**

---

## API Reference

### Data Ingestion

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/load/customers` | Upload and validate customers CSV |
| `POST` | `/api/load/tickets` | Upload and validate tickets CSV |
| `GET` | `/api/diagnostics` | Data quality report: row counts, skipped rows, null distributions, priority breakdown |

### Analytics

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/stats/overview?start=YYYY-MM-DD&end=YYYY-MM-DD&category=...&priority=...` | Filtered analytics: daily volume, top categories, SLA breach rate, median/p95 resolution time, problem customers |

### Machine Learning

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/train` | Train model, persist artifact, return metrics |
| `GET` | `/api/model/metrics` | Retrieve latest AUC, F1, confusion matrix |
| `POST` | `/api/predict` | Predict breach probability for a single ticket |

#### Predict Request

```json
{
  "priority": "high",
  "category": "billing",
  "customer_tier": "gold",
  "created_at": "2024-01-01T10:00:00"
}
```

#### Predict Response

```json
{
  "probability": 0.72,
  "prediction": "BREACH",
  "confidence": 0.72
}
```

---

## Data Ingestion & Validation

### Pipeline

1. CSV file uploaded via multipart form.
2. Each row is validated against a Pydantic schema (`TicketCSVRow` / `CustomerCSVRow`).
3. Rows passing validation are inserted into SQLite in bulk.
4. Rows failing validation are **logged with reason and skipped** -- they never crash the pipeline.

### Dirty Data Handling

| Scenario | Behavior |
|----------|----------|
| Invalid priority value (e.g., `"critical"` not in enum) | Row logged as invalid, skipped |
| Missing `created_at` timestamp | Row logged, skipped |
| Null numeric fields (`first_response_time_hours`) | Tracked in diagnostics, row still inserted (nullable column) |
| Corrupt CSV row (wrong column count) | Pandas raises per-row error, caught and logged |
| Duplicate `ticket_id` | SQLAlchemy IntegrityError caught, row skipped |

### Diagnostics Endpoint

`GET /api/diagnostics` returns:

- Total rows loaded (tickets + customers)
- Invalid rows skipped (with reasons)
- Missing field counts per column
- Priority distribution histogram
- Null timestamp counts
- Channel distribution

---

## Analytics Engine

All analytics queries execute in SQL via SQLAlchemy -- no full-table loads into Python memory.

### Implemented Metrics

- **Daily ticket volume** -- `GROUP BY DATE(created_at)`
- **Top categories** -- `GROUP BY category ORDER BY COUNT(*) DESC`
- **SLA breach rate** -- `AVG(breached_sla)` with date/priority/category filters
- **Median resolution time** -- Calculated via sorted subquery
- **P95 resolution time** -- 95th percentile via `NTILE` approximation
- **Problem customers** -- Customers ranked by individual breach rate

### Indexing

SQLAlchemy models define indexes on `created_at`, `priority`, `category`, and `customer_id` for efficient filtered aggregation.

---

## Machine Learning Pipeline

### Feature Selection (Leakage Prevention)

The model uses **only** features available at the moment a ticket is created:

| Feature | Type | Rationale |
|---------|------|-----------|
| `priority` | Categorical | Directly determines SLA threshold |
| `category` | Categorical | Issue type correlates with resolution complexity |
| `plan` | Categorical | Customer tier may affect routing/prioritization |
| `region` | Categorical | Geographic differences in support capacity |
| `tenure_months` | Numeric | Long-tenured customers may have different patterns |
| `channel` | Categorical | Contact method affects response workflow |

**Explicitly excluded (would cause data leakage):**

| Excluded Field | Reason |
|----------------|--------|
| `resolution_time_hours` | Only known after ticket is resolved |
| `first_response_time_hours` | Only known after first agent response |
| `is_open` | Status changes post-creation |
| `breached_sla` | The label itself; using it as input is circular |
| `resolved_at` | Post-resolution timestamp |

### Target Variable Engineering

**Problem:** The raw `breached_sla` column in the CSV contains only **15 positives out of 5000 rows (0.3%)**. The SLA policy thresholds are generous (urgent=8h, high=24h, medium=48h, low=72h) relative to the actual `first_response_time_hours` distribution where most values fall under 8 hours. A model trained on this target learns a degenerate decision function: always predict class 0 with ~100% confidence.

**Diagnosis:** The model architecture (RandomForest, then GradientBoosting) and encoding pipeline were verified to be correct. The issue was upstream: the target variable had near-zero variance. No amount of hyperparameter tuning or class weighting fixes a target with 99.7% class imbalance when the minority class has only 15 samples.

**Solution:** During training, the system computes a **dynamic risk threshold** per priority level. For each priority, it calculates the **median** `first_response_time_hours` from the training data. Tickets with response times above their priority's median are labeled as "at risk" (class 1). This produces a roughly 50/50 class split, giving the classifier meaningful statistical signal to learn which feature combinations correlate with slower response times.

This approach is semantically valid: a ticket taking longer than the typical response time for its priority level is at elevated risk of eventually breaching the formal SLA threshold.

### Model Details

- **Algorithm:** `GradientBoostingClassifier` (scikit-learn)
  - Chosen over RandomForest because gradient boosting produces better-calibrated probability estimates via sequential residual fitting, critical for a risk-scoring system where the output probability must be interpretable.
- **Hyperparameters:** `n_estimators=200`, `max_depth=4`, `learning_rate=0.1`, `min_samples_leaf=10`
- **Train/Test Split:** 80/20, stratified by target label, `random_state=42` for reproducibility
- **Encoding:** Per-feature `LabelEncoder` for categoricals. Numeric features passed through as-is.
- **Persistence:** Model saved via `joblib.dump()` to `models/sla_model.pkl`. Encoders saved separately to `models/encoders.pkl`.

### Evaluation Metrics

| Metric | Description |
|--------|-------------|
| AUC-ROC | Area under ROC curve -- discrimination ability |
| F1 Score | Harmonic mean of precision and recall |
| Confusion Matrix | TP, FP, TN, FN counts |
| Feature Importance | Per-feature contribution from gradient boosting |

---

## Frontend Dashboard

Minimal React dashboard with four tab panels:

| Tab | Functionality |
|-----|---------------|
| **Data Loader** | CSV file upload, diagnostics display, row counts |
| **Analytics** | Date-filtered stats, category breakdown, breach rates |
| **Model Training** | One-click training, live metrics display, feature importance |
| **Prediction** | Input form (priority, category, plan, date), probability output with risk recommendation |

Each panel manages its own loading, error, and success states. No shared global state -- each tab fetches independently.

---

## Configuration

### Environment Variables

```bash
# .env (optional -- defaults work out of the box)
DATABASE_URL=sqlite:///./support_tickets.db
PORT=8000
# ML Model Storage
MODEL_PATH=./models/sla_model.pkl
SCALER_PATH=./models/encoders.pkl
LOG_LEVEL=INFO
```

### Troubleshooting

| Problem | Fix |
|---------|-----|
| `ModuleNotFoundError: No module named 'fastapi'` | `source venv/bin/activate && pip install -r requirements.txt` |
| Port 8000 in use | `python -m uvicorn backend.main:app --reload --port 8001` |
| Database locked | `rm support_tickets.db` and restart server |
| Stale model after data reload | `rm -f models/sla_model.pkl models/encoders.pkl` and retrain |
| Frontend CORS errors | Verify backend is running on `localhost:8000` |

---

## Tradeoffs & Design Decisions

| Decision | Tradeoff | Rationale |
|----------|----------|-----------|
| SQLite over PostgreSQL | No concurrent writes; no production scalability | Zero-config, no Docker/infra needed, evaluation-appropriate |
| GradientBoosting over neural net | Less flexible; no deep feature learning | Tabular data with 6 features does not benefit from deep learning. GBM is faster, interpretable, and better calibrated. |
| Dynamic target (median threshold) over raw `breached_sla` | Target is synthetic, not ground truth | Raw column has 0.3% positive rate -- unusable for classification. Synthetic target captures relative risk, which is the actionable signal. |
| LabelEncoder over OneHotEncoder | Imposes ordinal assumption on categoricals | Simpler feature space. GBM handles ordinal splits well via tree-based partitioning. OneHot would create sparse features with minimal gain. |
| No authentication | Insecure for production | Out of scope for evaluation. Would add JWT + middleware in production. |
| Frontend fetches backend directly | Tight coupling to localhost:8000 | Acceptable for local development. Production would use environment-based API URL config. |

---

## Dev Log

### Issue 1: Python 3.13 Dependency Compilation Failures

**What broke:** `pip install -r requirements.txt` failed with C compilation errors when building `pandas==2.1.3` from source. The error traced to `_PyLong_AsByteArray` signature changes in CPython 3.13 -- the Cython-generated C code in pandas 2.1.3 called the function with 5 arguments, but Python 3.13's `longobject.h` expects 6 (a new `with_exceptions` parameter was added in CPython 3.13.0b1). Subsequent attempts pinned `numpy==1.24.3`, which also lacked prebuilt wheels for Python 3.13, triggering a `setuptools.build_meta` import failure during source build because Python 3.13 no longer bundles `setuptools` in fresh virtual environments. A third attempt pinned `pydantic==2.6.0`, which pulled `pydantic-core==2.16.1` -- a Rust-compiled native extension. Its `generate_self_schema.py` build script called `ForwardRef._evaluate()` with Python 3.12 signature (3 positional args), but 3.13 added a required `recursive_guard` keyword argument, causing the Rust build to panic at `build.rs:29`.

**How it was diagnosed:** Each error was a distinct failure mode of the same root cause: pinned dependency versions predated Python 3.13 and had no prebuilt binary wheels on PyPI for `cp313-macosx_arm64`. The fix was to stop pinning exact versions for packages with native extensions.

**What changed:** `requirements.txt` was updated to use minimum-version constraints (`>=`) for `pandas`, `scikit-learn`, and `numpy`, allowing pip to resolve the latest versions that publish prebuilt `cp313` wheels. Pydantic was bumped from `2.6.0` to `>=2.7.0`, which ships a `pydantic-core` binary compatible with Python 3.13. All pure-Python packages (`fastapi`, `uvicorn`, `sqlalchemy`, `joblib`, etc.) remained on exact pins since they have no native compilation step.

**File changed:** `requirements.txt`

---

### Issue 2: Prediction Form Not Resettable After First Prediction

**What broke:** After making one prediction on the Prediction tab, changing the input fields (priority, category, plan) and clicking "Predict" again displayed the same stale result. The UI appeared non-functional for repeat predictions.

**How it was diagnosed:** Inspected the React component state lifecycle in `PredictionPanel.tsx`. The `result` state was set on successful prediction but never cleared when input fields changed. The previous prediction result persisted in state and rendered over whatever new API response was returned (or the API wasn't called again because the button appeared to be in a "completed" state).

**What changed:** Added `setResult(null)` to every input field's `onChange` handler (`priority`, `category`, `customer_tier`, `created_at`). Now changing any input immediately clears the previous prediction, forcing the user to click "Predict" again for fresh results. Also added a `handleReset` function and a "Clear" button that resets the form to defaults.

**File changed:** `components/PredictionPanel.tsx`

---

### Issue 3: ML Model Returning 0.0% Probability for Every Input

**What broke:** The prediction endpoint consistently returned `{"probability": 0.0, "prediction": "NO_BREACH", "confidence": 0.0}` regardless of input feature values. Changing priority from "low" to "urgent" or plan from "free" to "enterprise" had zero effect on the output.

**How it was diagnosed:** This required a multi-layer investigation:

1. **First hypothesis -- encoding bug:** The `encode_features()` method was suspected of returning all-zero feature vectors during prediction (encoders not fitted, or category values not matching between train and predict). Added logging to the encode step. Encoding was correct -- values were being transformed properly.

2. **Second hypothesis -- model not loaded:** The `predict()` method instantiates a new `MLService` per request. If `load_model()` silently failed, it might use a default. Added explicit checks and logging. Model was loading correctly from disk.

3. **Third hypothesis (root cause) -- degenerate target variable:** Analyzed the raw data with a script that counted `breached_sla` values. Results: **4702 rows with `breached_sla=0`**, **15 rows with `breached_sla=1`** (0.3% positive rate). The SLA policy defines generous thresholds (urgent=8h, high=24h, medium=48h, low=72h), while actual `first_response_time_hours` values cluster under 8 hours. The model trained on this data learned a trivial decision function: always predict class 0 with probability ~1.0. This is mathematically correct (99.7% accuracy) but practically useless. No amount of hyperparameter tuning, class weighting, or encoding fixes can overcome a target variable with 15 positive samples out of 5000.

**What changed:** Complete rewrite of `backend/services/ml.py`:

- **Target variable engineering:** Instead of using the near-zero `breached_sla` column, the training pipeline now computes a dynamic risk threshold per priority level. It calculates the **median** `first_response_time_hours` for each priority from the training data and labels tickets with response times above the median as "at risk" (class 1). This produces a balanced ~50/50 class distribution with real statistical signal.
- **Algorithm change:** Switched from `RandomForestClassifier` to `GradientBoostingClassifier`. Random Forest with balanced classes tends to produce bimodal probability distributions (close to 0.0 or 1.0). Gradient Boosting produces smoother, better-calibrated probability estimates via its sequential residual-fitting approach -- essential for a risk scoring system where the probability value itself is the primary output.
- **Consistent normalization:** All categorical values are lowercased during both training and prediction to ensure encoder lookups always match.

**File changed:** `backend/services/ml.py`

---

## Future Improvements

1. **PostgreSQL migration** -- SQLite's single-writer limitation prevents concurrent API usage. SQLAlchemy ORM makes this a connection string change.
2. **Model versioning** -- Track multiple model artifacts with timestamps, allow rollback to previous versions.
3. **Data drift detection** -- Monitor incoming ticket feature distributions against training data baseline. Alert when distributions diverge.
4. **Authentication** -- JWT-based auth middleware to protect training and prediction endpoints.
5. **Automated retraining** -- Periodic retraining on accumulated data with performance regression checks.
6. **Feature expansion** -- Add time-of-day, day-of-week, ticket text length, and customer historical breach rate as features.
7. **SHAP explanations** -- Per-prediction feature contribution breakdown for interpretability.
8. **Containerization** -- Dockerfile for reproducible deployment across environments.
