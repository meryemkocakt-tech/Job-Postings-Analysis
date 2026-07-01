# Analysis and Visualization of Term Relationships in Job Postings

A full-stack NLP system that extracts, analyzes, and visualizes technical skill relationships from 110,000+ LinkedIn job postings. The system identifies which programming languages, tools, and technologies are commonly required together in job advertisements, models these relationships as a co-occurrence network, and presents the results through an interactive dashboard.

---

## What Does This Project Do?

Job postings often list multiple technical skills together. This system answers the question: **which skills appear together most often, and how strong are those relationships?**

- Extracts technical terms from free-text job descriptions using NLP
- Builds a co-occurrence matrix measuring how frequently skill pairs appear in the same posting
- Weights connections using PMI (Pointwise Mutual Information) to distinguish genuine relationships from coincidental ones
- Visualizes results as interactive network graphs, heatmaps, and charts
- Provides a REST API for querying skill relationships programmatically

---

## Project Structure

```
Group13-Project-Source-Codes/
├── docker-compose.yml
├── jobsdb_backup.sql        ← Ready-to-use database backup
├── edges.csv                ← Pre-computed co-occurrence edges
├── data/
│   └── unified_jobs.csv     ← Place dataset here before running
├── fastapi-analyzer/
│   ├── job_analyzer.py      ← FastAPI endpoints
│   ├── extractor.py         ← Core NLP extraction engine
│   ├── ontology.py          ← Technology dictionary (65 terms, 150+ aliases)
│   ├── preprocessor.py      ← Text cleaning and normalization
│   ├── analytics.py         ← Aggregate computation
│   ├── groq_classifier.py   ← Groq LLM integration for term discovery
│   ├── db_helpers.py        ← Database operations
│   └── tests/               ← 369 automated tests
└── streamlit-app/
    ├── app_task3.py         ← Main Streamlit dashboard
    ├── db.py                ← Database connection helpers
    └── insight_cards.py     ← Insight card generation
```

---

## Requirements

### Hardware
| Requirement | Minimum |
|---|---|
| RAM | 16 GB (n8n alone requires 10 GB allocated to Docker) |
| Free disk space | 5 GB |

### Software
| Requirement | Version |
|---|---|
| Docker Desktop | v24 or later |
| Operating System | Windows 10/11, macOS 12+, or Ubuntu 20.04+ |

> No Python, Node.js, or any other runtime needs to be installed manually. Everything runs inside Docker containers.

---

## Installation

### Step 1 — Install and Start Docker Desktop

Download from https://www.docker.com/products/docker-desktop and install.

Wait until Docker Desktop shows **"Engine running"** (green indicator):
- **Windows:** Docker whale icon in the system tray (bottom right)
- **macOS:** Docker icon in the menu bar (top right)

### Step 2 — Set Docker Memory to at Least 12 GB

This step is required. The system will crash on startup without it.

1. Open Docker Desktop
2. Go to **Settings → Resources**
3. Set the **Memory** slider to at least **12 GB**
4. Click **Apply & Restart**

### Step 3 — Open Terminal in the Project Folder

**Windows:** Open File Explorer, navigate to the project folder, click the address bar, type `cmd`, press Enter.

**macOS:** Open Finder, navigate to the project folder, right-click → **New Terminal at Folder**.

**Linux:**
```bash
cd /path/to/project
```

### Step 4 — Place the Dataset

Copy `unified_jobs.csv` into the `data/` folder inside the project directory.

**Windows:** `C:\path\to\project\data\unified_jobs.csv`

**macOS/Linux:** Open `docker-compose.yml` and replace both occurrences of `C:/n8n/data` with your actual data folder path.

### Step 5 — Start the System

```bash
docker compose up -d --build
```

> On some systems the command may be `docker-compose up -d --build` (with a hyphen). If you get a "command not found" error, try the hyphenated version.

On first run, Docker builds the images and downloads the spaCy language model. This may take **5–15 minutes**. Subsequent starts are much faster.

### Step 6 — Verify All Services Are Running

```bash
docker compose ps
```

All 5 services should show **Up**:

```
NAME                STATUS
n8n-analyzer-1      Up
n8n-n8n-1           Up
n8n-pgadmin-1       Up
n8n-postgres-1      Up
n8n-streamlit-1     Up
```

Then verify the API is responding:
```bash
curl -s http://localhost:8000/health
```

---

## Quick Start with Database Backup (Recommended)

If `jobsdb_backup.sql` is present, you can skip the full import and restore the database directly.

**Windows:**
```bash
docker exec -i n8n-postgres-1 psql -U n8n -d jobsdb < jobsdb_backup.sql
```

**macOS / Linux:**
```bash
cat jobsdb_backup.sql | docker exec -i n8n-postgres-1 psql -U n8n -d jobsdb
```

Then recompute analytics:
```bash
curl -X POST http://localhost:8000/compute-analytics
```

Then open the dashboard at **http://localhost:8501**

---

## Running the Full Pipeline from Scratch

### Step 1 — Import the CSV
```bash
# macOS / Linux
curl -X POST http://localhost:8000/process-csv \
  -H "Content-Type: application/json" \
  -d '{"file_path": "/data/files/unified_jobs.csv"}'

# Windows
curl -X POST http://localhost:8000/process-csv -H "Content-Type: application/json" -d "{\"file_path\": \"/data/files/unified_jobs.csv\"}"
```

> This processes 113,562 rows and takes 10–15 minutes. Do not interrupt.

### Step 2 — Compute Analytics
```bash
curl -X POST http://localhost:8000/compute-analytics
```

### Step 3 — (Optional) Expand Term Dictionary via Groq LLM
```bash
curl -X POST "http://localhost:8000/analyze-unknown-terms?limit=10000"
```

> Groq free tier: ~400–500 calls/day (~10,000 postings). If quota is exhausted, the system stops safely without corrupting the database.

### Step 4 — Open the Dashboard
Navigate to **http://localhost:8501**

---

## Service URLs

| Interface | URL | Username | Password |
|---|---|---|---|
| Streamlit Dashboard | http://localhost:8501 | — | — |
| FastAPI Docs | http://localhost:8000/docs | — | — |
| n8n Workflow | http://localhost:5678 | admin | admin |
| pgAdmin | http://localhost:5050 | admin@admin.com | admin |
| PostgreSQL | localhost:5432 | n8n | n8npassword |

> These credentials are for local development only. Do not expose the PostgreSQL port publicly.

---

## Stopping and Restarting

Stop all services while preserving data:
```bash
docker compose down
```

Start again later without re-importing:
```bash
docker compose up -d
```

> ⚠️ **WARNING:** Do NOT run `docker compose down -v` unless you intend to permanently delete all data.

---

## Troubleshooting

### "command not found" or "Cannot connect to Docker daemon"
**Cause:** Docker Desktop is not installed or not running.  
**Fix:** Install Docker Desktop and wait until it shows "Docker Desktop is running".

### n8n container keeps restarting or crashing
**Cause:** Insufficient RAM allocated to Docker.  
**Fix:** Docker Desktop → Settings → Resources → Memory → set to 12 GB → Apply & Restart.

### Dashboard is empty or charts not showing
1. Check whether the import completed:
```bash
docker exec -i n8n-postgres-1 psql -U n8n -d jobsdb -c "SELECT COUNT(*) FROM job_postings;"
```
2. Recompute analytics:
```bash
curl -X POST http://localhost:8000/compute-analytics
```
3. Hard refresh the browser: `Ctrl+Shift+R`
4. Restart Streamlit:
```bash
docker compose restart streamlit
```

### A service shows "Exit" or "Restarting" in docker compose ps
Check the logs of the failing service:
```bash
docker compose logs analyzer
docker compose logs streamlit
docker compose logs postgres
```

### General Debugging Commands
```bash
# Watch all container logs live
docker compose logs -f

# Open a shell inside a container
docker exec -it n8n-analyzer-1 bash

# Export a fresh database backup
docker exec n8n-postgres-1 pg_dump -U n8n jobsdb > jobsdb_backup.sql

# Full reset — WARNING: all database data will be permanently lost
docker compose down -v
```

---

## Running Tests

```bash
# Full test suite
docker exec -it n8n-analyzer-1 python -m pytest tests/ -q

# Specific file
docker exec -it n8n-analyzer-1 python -m pytest tests/test_extractor.py -v

# Interactive demo menu
docker exec -it n8n-analyzer-1 python tests/test_menu.py
```

Expected output: `369 passed, 22 xfailed`

> The 22 xfailed results are expected and document known system limitations — they are not errors.

---

## Dataset

LinkedIn Job Postings — Arshkon (Kaggle, 2024)  
https://www.kaggle.com/datasets/arshkon/linkedin-job-postings

---

## Team

| Name | Responsibility |
|---|---|
| Ahmet Celal Koç | n8n, Docker, pipeline integration |
| Hasan Mert Yıldırım | Dataset, database design |
| Güray Tahan | Streamlit UI, visualization |
| Hüseyin Yiğit Efil | Network analysis, graph metrics |
| Meryem Nur Koçak | Co-occurrence computation, unit testing |
| Melisa Zeynep Sarıgüzel | Algorithm development, validation |
| Meryem Esma Eröz | NLP preprocessing |

## Course

COM6064 — Istanbul Kültür University, 2026
