# Troyreece Customer Intelligence

A complete customer segmentation platform: synthetic business data, an unsupervised machine learning
pipeline, a REST backend with database storage, versioned and retrainable models, and an enterprise
dashboard. Built from the simple KMeans tutorial approach (RFM style features, scaling, elbow method)
and extended into a production-style system.

Dashboard address: **http://troyreece** (see "Open it at http://troyreece" below).

## Screenshots

| | |
|---|---|
| Overview: `docs/screenshots/02-overview.png` | Segments: `docs/screenshots/03-segments.png` |
| Segment profile: `docs/screenshots/04-segment-detail.png` | Customers: `docs/screenshots/05-customers.png` |
| Customer detail: `docs/screenshots/06-customer-detail.png` | Movement: `docs/screenshots/07-movement.png` |
| Segment finder: `docs/screenshots/08-segment-finder.png` | Sign in: `docs/screenshots/01-login.png` |

## Run it step by step in the VS Code terminal

These steps work on a normal VS Code terminal with no Docker and no administrator rights.

### Windows (PowerShell)

1. Unzip the project and open the folder in VS Code (File, Open Folder, choose `troyreece-segmentation`).
2. Open a terminal: Terminal, New Terminal. It should say `PS` and end with the project folder path.
3. Confirm Python is installed (3.10 or newer):
   ```
   python --version
   ```
4. Create a virtual environment (once):
   ```
   python -m venv .venv
   ```
5. Allow scripts for this terminal window only, then activate the environment:
   ```
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
   .\.venv\Scripts\Activate.ps1
   ```
   The prompt now starts with `(.venv)`. Repeat this step each time you open a new terminal.
6. Install the packages (once, takes a minute or two):
   ```
   pip install -r requirements.txt
   ```
7. Create your settings file (once):
   ```
   copy .env.example .env
   ```
8. Prepare the database, demo data and model (once, about 30 seconds):
   ```
   python -m app.cli bootstrap
   ```
   Wait for the word `Ready.`
9. Start the app:
   ```
   uvicorn app.main:app --port 8000
   ```
10. Open **http://localhost:8000** in your browser and sign in as `analyst` / `Insights@2026`.
11. Stop the app with `Ctrl+C` in the terminal. To start it again later, repeat steps 5 and 9 only.

### Linux and Ubuntu (VS Code terminal)

1. Open the project folder in VS Code (File, Open Folder) and open a terminal (Terminal, New Terminal).
2. Confirm Python is installed, and install the virtual environment support if needed:
   ```
   python3 --version
   sudo apt install python3-venv python3-pip
   ```
3. Create and activate a virtual environment:
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   ```
   The prompt now starts with `(.venv)`. Repeat the `source` line each time you open a new terminal.
4. Install the packages (once):
   ```
   pip install -r requirements.txt
   ```
5. Create your settings file (once):
   ```
   cp .env.example .env
   ```
6. Prepare the database, demo data and model (once, about 30 seconds):
   ```
   python -m app.cli bootstrap
   ```
   Wait for the word `Ready.`
7. Start the app:
   ```
   uvicorn app.main:app --port 8000
   ```
8. Open **http://localhost:8000** in your browser and sign in as `analyst` / `Insights@2026`.
9. Stop the app with `Ctrl+C`. To start it again later, repeat steps 3 (activate only) and 7.

### Use the address http://troyreece from the VS Code terminal

Do this after the steps above work on http://localhost:8000.

Windows: close VS Code, then reopen it with **Run as administrator** (right-click the VS Code icon). In its terminal:
```
.\scripts\add_hosts_entry.ps1
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 0.0.0.0 --port 80
```
Open **http://troyreece**. If port 80 is busy, use `--port 8000` and open **http://troyreece:8000**.

Linux and Ubuntu:
```
sudo ./scripts/add_hosts_entry.sh
sudo .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 80
```
Open **http://troyreece**, or run without `sudo` on port 8000 and open **http://troyreece:8000**.

### Common problems in the VS Code terminal

| Message | Fix |
|---|---|
| `sudo` is not recognised | You are on Windows. Use the Windows steps and `add_hosts_entry.ps1`, not the `.sh` script. |
| `Activate.ps1 cannot be loaded` | Run the `Set-ExecutionPolicy` line from step 5 first. |
| `python` is not recognised | Reinstall Python from python.org and tick "Add Python to PATH", then reopen VS Code. |
| `Address already in use` | Another program uses that port. Use `--port 8001` and open that port instead. |
| Page says segments are being prepared | Training is still running on the first start. Wait a minute and refresh. |

## Quick start

### Option A: Docker (recommended, includes PostgreSQL and web server)

```
cp .env.example .env          # edit passwords and SECRET_KEY
sudo ./scripts/add_hosts_entry.sh      # Windows: .\scripts\add_hosts_entry.ps1 as Administrator
docker compose up -d --build
```

Open **http://troyreece**. The first start generates synthetic data and trains the model (about 30 seconds).

### Option B: Plain Python (SQLite, no Docker)

```
./run.sh                      # Windows: run.bat
```

Open http://localhost:8000, or http://troyreece:8000 after adding the hosts entry.
For exactly http://troyreece on port 80: `sudo PORT=80 ./run.sh`.

### Sign in

| Role | Username | Password | Can do |
|---|---|---|---|
| Analyst | `analyst` | `Insights@2026` | Use the dashboard |
| Administrator | `admin` | `Troyreece@2026` | Dashboard plus operations API |

Change these in `.env` before any real deployment (`ADMIN_PASSWORD`, `VIEWER_PASSWORD`, `SECRET_KEY`).

## Open it at http://troyreece

A web address without a dot such as `troyreece` is a private hostname, so your computer must be told where it
lives. That is one line in the hosts file, which the helper scripts add for you:

- Linux and macOS: `sudo ./scripts/add_hosts_entry.sh` (adds `127.0.0.1 troyreece`)
- Windows (Administrator PowerShell): `.\scripts\add_hosts_entry.ps1`
- Other computers on your network: run the script with the server's IP, for example
  `sudo ./scripts/add_hosts_entry.sh 192.168.1.20`

The address is controlled by one setting, `APP_DOMAIN` in `.env`:

| Goal | `APP_DOMAIN` | Result |
|---|---|---|
| Private name on your machine or LAN | `http://troyreece` | http://troyreece |
| Public website | `troyreece.com` (or any domain you own) | https://troyreece.com with automatic HTTPS |

For a public site, create a DNS A record pointing the domain at your server and open ports 80 and 443.

## Deploy to a web server

- **Docker host** (any VPS): copy the folder, set `.env`, run `docker compose up -d --build`.
- **Ubuntu or Debian without Docker**: `sudo ./deploy/install_ubuntu.sh troyreece.com` installs Python, the
  application as a systemd service and Caddy as the web server with automatic HTTPS.
- **Platform services** (Render, Railway, Fly.io, Azure, AWS): use the included `Dockerfile`, set `DATABASE_URL`
  to a managed PostgreSQL database and set the environment variables from `.env.example`.

## What is where

```
app/            Backend (FastAPI, SQLAlchemy)
  api/          dashboard.py (business insight), admin.py (operations), auth.py
  ml/           features, preprocessing, model selection and training, segment naming, scoring
  analytics.py  Read-only queries behind the dashboard
  synthetic.py  Synthetic data generator (seven hidden behavioural groups)
  ingest.py     CSV import with column-name matching and validation
  cli.py        Operations command line
frontend/       Dashboard (HTML, CSS, JavaScript, Chart.js and fonts bundled, no CDN needed)
deploy/         Caddyfile, systemd unit, Ubuntu installer, container entrypoint
tests/          Automated tests
```

### Backend and dashboard are separate on purpose

The dashboard shows business insight only: customers, revenue, segments, movement and recommended actions.
Everything operational lives in the backend and is never rendered in the dashboard: model metrics, candidate
comparison, hyper-parameters, training controls, data import, run history and rollback. These are reached
through the admin API (`/api/v1/admin`, administrator login required), the command line, or the API docs at
`/api/docs`. An automated test confirms that dashboard responses contain no model internals.

## How the model works

1. **Features per customer** from the transaction history: recency, frequency, monetary value, average order
   value, discount share, return rate, category breadth and tenure. Demographics are not used for clustering;
   they are used afterwards to describe each segment.
2. **Preprocessing**: log transform of skewed measures, winsorising at the 1st and 99th percentile,
   standardisation, then domain weights (recency is emphasised because it is the earliest warning of churn
   and would otherwise be drowned out by correlated spend measures).
3. **Model selection**: KMeans and Gaussian Mixture models for every k from `K_MIN` to `K_MAX`, scored by
   silhouette, Davies-Bouldin, Calinski-Harabasz and stability across random restarts (adjusted Rand index).
   Candidates with tiny clusters or low stability are rejected. Among the best, the richer segmentation wins.
   This replaces the manual elbow plot in the original tutorial.
4. **Naming**: each cluster is matched to a business segment (Champions, Loyal Customers, Big Spenders,
   Promising Newcomers, Discount Seekers, At Risk, Hibernating, Occasional Buyers) using an optimal assignment,
   each with a recommended action. Naming rules are in `app/ml/naming.py`.
5. **Storage**: every run is versioned in the database with its metrics, parameters, segment definitions and
   per-customer assignments, plus a saved model file for scoring new profiles.

On the bundled synthetic data the model recovers the hidden groups with an adjusted Rand index of about 0.87
(checked by `tests/test_pipeline.py`).

## Retraining

The model is retrained whenever you choose, and each run is a new version you can roll back to.

```
python -m app.cli retrain                          # reselect the best model on current data
python -m app.cli retrain --n-clusters 6           # force a number of segments
python -m app.cli retrain --algorithms kmeans
python -m app.cli runs                             # list versions with metrics
python -m app.cli activate 3                       # roll back to version 3
```

API equivalents (administrator token): `POST /api/v1/admin/retrain`, `GET /api/v1/admin/runs`,
`POST /api/v1/admin/runs/{id}/activate`. Set `RETRAIN_INTERVAL_HOURS=24` for automatic daily retraining.
Importing new data retrains automatically unless you pass `--no-retrain`.

## Using your own data

Prepare two CSV files (templates in `data/templates/`). Column names are matched case-insensitively against
common aliases (for example `CustomerID`, `Invoice Date`, `Total`), so most exports load without renaming.

| File | Required columns | Optional columns |
|---|---|---|
| transactions | `customer_id`, `order_date`, `amount` | `order_id`, `category`, `channel`, `discount_pct` (0 to 100), `is_returned` |
| customers | `customer_id` | `full_name`, `signup_date`, `age`, `gender`, `region`, `acquisition_channel`, `annual_income`, `loyalty_member` |

```
python -m app.cli import --transactions transactions.csv --customers customers.csv
python -m app.cli import --transactions new_orders.csv --append       # add recent orders
```

Or call `POST /api/v1/admin/data/import` with the files. Then set `AUTO_SEED_SYNTHETIC=false` so demo data is
never regenerated. To see the expected format, run `python -m app.cli export-sample ./sample`.
The dashboard, filters, segment names and actions all work unchanged on real data.

## Tests

```
pip install -r requirements-dev.txt
pytest -q tests
```

Covers segment recovery, authentication, backend/dashboard separation, retraining and rollback, and CSV import.

## Regenerating screenshots

```
pip install playwright && playwright install chromium
python scripts/capture_screenshots.py --url http://troyreece
```

## Configuration reference

All settings are environment variables (see `.env.example`): `APP_DOMAIN`, `DATABASE_URL`, `SECRET_KEY`,
`ADMIN_USERNAME`, `ADMIN_PASSWORD`, `VIEWER_USERNAME`, `VIEWER_PASSWORD`, `AUTO_SEED_SYNTHETIC`,
`SYNTHETIC_CUSTOMERS`, `K_MIN`, `K_MAX`, `KEEP_RUNS`, `RETRAIN_INTERVAL_HOURS`, `CURRENCY`.

## Scaling notes

The dashboard caches the active run in memory and aggregates with pandas, which is comfortable for hundreds
of thousands of customers and a few million transactions. Beyond that, move the heavy aggregations in
`app/analytics.py` into SQL or materialised views. Run one scheduler only if you scale to many replicas.