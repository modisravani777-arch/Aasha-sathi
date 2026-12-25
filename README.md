# ArogyaSathi — PHC and Sub-Centre Community Care

ArogyaSathi is a full-stack healthcare operations workspace for **Primary Health Centres (PHCs)** and **Sub-Centres (SCs)**. It connects facility doctors, ANMs, and ASHAs to manage households, clinical registers, village catchments, medical camps, unified schedules, and **ML-powered medical camp requirement prediction (`YES` / `NO`)**.

> **Data notice:** This project handles healthcare records using public geographic coordinates (LGD 2022 / PMGSY) combined with synthetic worker, household, and camp-demand records. Do not deploy with real patient data without proper privacy, consent, and production authentication controls.

---

## Key Features

- **PHC & Sub-Centre Hierarchy (`/app/network`)**: View PHCs, linked Medical Officers/Doctors, Sub-Centres, approved affiliations, and associated villages.
- **Separate Worker Profiles & Availability**: Dedicated views and APIs for **PHC Doctors**, **ANM Workers**, and **ASHA Workers** with live availability statuses (`AVAILABLE`, `ON_DUTY`, `FIELD_VISIT`, `CAMP_DUTY`, `ON_LEAVE`, `UNAVAILABLE`).
- **Neighbouring Sub-Centre Fallback**: Automatically detects villages where no ANM or ASHA is available and displays the **3 nearest neighbouring Sub-Centres** (Haversine distance in km, backup ANMs, ASHAs, and contact phone numbers).
- **Connected Household & Clinical Registers (`/app/registers`, `/app/villages`)**: Live PostgreSQL-backed patient records (`members`, `households`, `ashas`), ANC pregnancies, immunisation, NCD tracking, and danger escalations.
- **Medical Camp Management (`/app/network` → Medical Camps)**: Create, track, and complete planned and historical medical camps (screenings, high-risk cases identified, referrals made, outcomes).
- **Unified Schedule Calendar (`/app/calendar`)**: Filter schedules across **All Schedules**, **PHC Doctors**, **ANMs**, **ASHAs**, and **Medical Camps**.
- **ML Medical Camp Requirement Predictor (`YES` / `NO`)**: Trained `scikit-learn` pipeline serialized to `camp_predictor.pkl` that scores every village and powers an interactive what-if simulator.
- **Facility Messaging, Reports & Inventory**: Secure PHC ↔ Sub-Centre messages (`/app/communications`), analytics & downloadable reports (`/app/reports`), notifications (`/app/notifications`), and cold-chain inventory (`/app/inventory`).
- **Offline Protocol Companion**: Rule/BM25-based helper for NHM clinical protocols when `H5_DATA_DIR` is configured.

---

## Architecture

```text
Browser (React 18, TypeScript, Vite, TailwindCSS)
  └── FULL_CODE/web/
        └── Session + CSRF JSON API
              └── FULL_CODE/backend/ (Django 5.2)
                    ├── core/api_views/   (auth, facilities, registers, staff, workers, camps, analytics, schedules, reports, communications)
                    ├── core/services/    (camp_ml.py inference, geo.py Haversine neighbour fallback)
                    ├── core/management/  (load_arogyasati_data bulk CSV loader)
                    ├── core/migrations/  (versioned schema migrations 0001–0010)
                    ├── ml_models/        (train_camp_model.py, camp_demand_training.csv, camp_predictor.pkl, camp_model_metrics.json)
                    └── PostgreSQL / Neon (neondb)
```

---

## Requirements

- **Python** 3.12+
- **Node.js** 20+ and `npm`
- **PostgreSQL** database (configured for Neon PostgreSQL)

---

## Setup & Running Locally

### 1. Configure Environment Variables

Copy the example files (never commit real `.env` files):

```bash
cp FULL_CODE/backend/.env.example FULL_CODE/backend/.env
cp FULL_CODE/web/.env.example FULL_CODE/web/.env
```

In `FULL_CODE/backend/.env`, configure:
- `DATABASE_URL` — PostgreSQL connection string
- `DIRECT_URL` — direct PostgreSQL connection string
- `DJANGO_SECRET_KEY` — unique secret key (`python -c "import secrets; print(secrets.token_urlsafe(64))"`)
- `DJANGO_DEBUG=True` — for local development only (enables email/password login and terminal OTP)
- `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`

> **DNS tip:** If your local network DNS refuses to resolve `*.neon.tech`, switch DNS to `8.8.8.8` / `1.1.1.1` or append `&hostaddr=<resolved_ip>` to `DATABASE_URL` for `psycopg`.

### 2. Backend Setup (Django + ML Dependencies)

```bash
cd FULL_CODE/backend
python3 -m venv .venv
source .venv/bin/activate        # On Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 127.0.0.1:8001
```

> If you run Django on port `8000` instead of `8001`, omit `VITE_DJANGO_PROXY_TARGET` in the frontend command below (the Vite proxy defaults to `http://127.0.0.1:8000`).

### 3. Load Dataset into PostgreSQL (Optional / Idempotent)

Loads PHCs, Doctors, Sub-Centres, ANMs, ASHAs, Villages, Danger Escalations, and sample Medical Camps from the Arogyasati dataset directory without duplicating existing records:

```bash
cd FULL_CODE/backend
python manage.py load_arogyasati_data --dataset-dir /path/to/Arogyasathi/dataset
```

### 4. Frontend Setup (React + Vite)

In a separate terminal:

```bash
cd FULL_CODE/web
npm ci
VITE_DJANGO_PROXY_TARGET="http://127.0.0.1:8001" npm run dev
```

Open [http://localhost:5173/](http://localhost:5173/) in your browser.

---

## Development Sign-In Accounts

All seeded development accounts use the password **`Arogya@123`** (available only when `DJANGO_DEBUG=True`).

| Facility Role | Code | Facility Name | Email |
| :--- | :--- | :--- | :--- |
| PHC | `PHC-01` | PHC Vellanki | `phc.vellanki@arogyasathi.test` |
| PHC | `PHC-02` | PHC Revidi | `phc.revidi@arogyasathi.test` |
| PHC | `PHC-03` | PHC Padmanabham | `phc.padmanabham@arogyasathi.test` |
| PHC | `AS-PH-D8E7CB` | Chandrapuri Model PHC | `demo.phc@arogyasathi.test` |
| Sub-Centre | `SC-01` – `SC-09` | K.Nagarapalem … Maddi Sub-Centre | `sc01@arogyasathi.test` … `sc09@arogyasathi.test` |
| Sub-Centre | `SC-CDP-DEMO-001` | Chandrapuri Sub-Centre | `demo.subcentre@arogyasathi.test` |

---

## Machine Learning: Medical Camp Requirement Predictor

- **Script:** `FULL_CODE/backend/ml_models/train_camp_model.py`
- **Dataset:** `FULL_CODE/backend/ml_models/camp_demand_training.csv` (1,800 rows: 1,440 train / 360 held-out test, 15 features, 52% positive rate)
- **Saved Model:** `FULL_CODE/backend/ml_models/camp_predictor.pkl` (`SimpleImputer` → `StandardScaler` → `LogisticRegression`)
- **Metrics:** `FULL_CODE/backend/ml_models/camp_model_metrics.json`

### Retrain the Model

```bash
cd FULL_CODE/backend
python ml_models/train_camp_model.py
```

### Evaluation Results (5-Fold Stratified CV + 20% Held-Out Test Set)

| Model | CV ROC-AUC | Test Accuracy | Test Precision | Test Recall | Test F1 | Test ROC-AUC |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **LogisticRegression (Selected)** | **0.9974** | **97.5%** | **0.9785** | **0.9733** | **0.9759** | **0.9985** |
| GradientBoosting | 0.9905 | 94.2% | 0.9511 | 0.9358 | 0.9434 | 0.9929 |
| RandomForest | 0.9796 | 89.7% | 0.9076 | 0.8930 | 0.9003 | 0.9751 |

**Input Features (15):** `population`, `households`, `distance_to_phc_km`, `pregnant_women_count`, `high_risk_pregnancy_count`, `children_under_5`, `overdue_vaccine_pct`, `malnutrition_cases`, `ncd_patients_count`, `uncontrolled_ncd_count`, `recent_danger_escalations_30d`, `missed_visits_count`, `days_since_last_camp`, `asha_count`, `anm_available`.

> Because the original dataset contained no historical camp `YES/NO` labels, `camp_demand_training.csv` is synthetically generated and calibrated to NHM outreach thresholds. Replace it with real historical camp records and re-run `train_camp_model.py` when available.

---

## Key API Endpoints

All endpoints below are prefixed with `/api/` and require an authenticated session unless noted.

- **Auth:** `GET auth/csrf/`, `GET auth/session/`, `POST auth/email-login/`, `POST auth/otp/request/`, `POST auth/otp/verify/`, `POST auth/logout/`
- **Network & Hierarchy:** `GET network/` (PHCs → Doctors → Sub-Centres → ANMs/ASHAs → Villages + ML camp predictions + neighbour fallback)
- **Separate Worker Rosters & Availability:** `GET doctors/`, `GET anms/`, `GET ashas/`, `GET|POST availability/`
- **Medical Camps & ML:** `GET|POST camps/`, `PUT|DELETE camps/<uuid:camp_id>/`, `GET|POST camps/predict/`, `GET camps/model-metrics/`
- **Schedules:** `GET|POST schedules/` (supports `?worker_role=DOCTOR|ANM|ASHA|CAMP`), `PUT|DELETE schedules/<uuid:schedule_id>/`
- **Clinical & Operations:** `GET|POST registers/`, `GET|POST inventory/`, `GET|POST villages/`, `GET stats/`, `GET analytics/`, `GET|POST reports/`, `GET reports/<uuid:report_id>/download/`
- **Collaboration:** `GET|POST affiliations/`, `GET|POST communications/`, `GET notifications/`
- **Companion:** `POST companion/answer/`, `GET companion/visit-list/`

---

## Testing & Verification

### Backend Tests (in-memory SQLite, does not touch Neon)

```bash
cd FULL_CODE/backend
DJANGO_TEST_DATABASE_URL=sqlite:///:memory: python manage.py test core
```

### Frontend Build & Checks

```bash
cd FULL_CODE/web
npm run build
npm run lint
npm run format:check
```

### Backend Lint & Audit

```bash
cd FULL_CODE/backend
ruff check core arogyasathi manage.py
pip-audit -r requirements.txt
```

---

## Limitations

- Email/password sign-in and terminal OTP delivery are development-only (`DJANGO_DEBUG=True`); configure production authentication/SMS delivery before deploying.
- Camp prediction currently uses a calibrated synthetic training dataset (`camp_demand_training.csv`).
- Historical camp records and some facility/worker records are synthetic/derived for demonstration.
- No explicit distribution license has been selected for this repository.
