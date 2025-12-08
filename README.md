# Fitbit Natural Language Query Project

Ask questions in plain English and get answers from your Fitbit dataset. This repo includes a Streamlit UI, an NL→SQL brain, and a provider toggle for OpenAI or Google Gemin

## Quick Start

### Prerequisites
- Python 3.11+
- PostgreSQL (local or Docker)
- Git

### Setup (Windows PowerShell)

```powershell
# 1. Clone repository
git clone <repository-url>
cd fitbit-nlq-project

# 2. Create virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
# Edit .env file with your PostgreSQL credentials:
#   DB_USER=postgres
#   DB_PASSWORD=1234
#   DB_NAME=fitbit_project_db
#   DB_HOST=localhost
#   DB_PORT=5432
#   GOOGLE_API_KEY=your_api_key
#   OPENAI_API_KEY=your_api_key
#   LLM_PROVIDER=gemini

# 5. Download data (optional if already have CSV files)
# Place CSV files in data/ folder with structure:
#   data/3_12_to_4_11/
#   data/4_11_to_5_12/

# 6. Import data to PostgreSQL (optional if already loaded)
python .\data_upload.py

# 7. (Optional) Unify per-range tables into *_unified tables
python .\unify_table.py

# 8. (Optional) Fix important data types & add indexes
python .\fix_data_types.py

# 9. Verify tables and row counts
python .\check_db.py
```

---

## Current Database

**Database**: `fitbit_project_db`  
**Tables**: 18 unified tables  
**Records**: ~14.3 million rows  
**Period**: March 12 - May 12, 2016

### Table Categories
- **Daily** (4 tables): Activity, calories, intensities, steps
- **Hourly** (3 tables): Calories, intensities, steps
- **Minute** (8 tables): Calories, intensities, METs, steps, sleep (narrow & wide formats)
- **Heart Rate** (1 table): 3.6M second-by-second measurements
- **Sleep** (2 tables): Daily summaries, minute-level stages
- **Body Metrics** (1 table): Weight logs

---

## Project Goals

Build a system that allows users to:
- Ask questions in plain English: *"How many steps did I take yesterday?"*
- Get natural language answers: *"You took 8,542 steps yesterday."*
  
---

## Technology Stack

- Python 3.11
- PostgreSQL + SQLAlchemy
- Pandas, python-dotenv
- LangChain (prompt+LLM chain), langchain-openai, langchain-google-genai
- Streamlit UI
- Docker (optional)

### Provider options
- OpenAI: default model gpt-4o-mini
- Google Gemini: default model gemini-2.5-flash (configurable)

---

## Project Structure

```
fitbit-nlq-project/
├── nlq_brain.py                     # NL→SQL brain (prompt→LLM→SQL), execution safety
├── streamlit_app.py                 # Streamlit UI (NL and SQL modes)
├── check_db.py                      # Database inspection utility
├── data_upload.py                   # Recursive CSV→Postgres importer
├── unify_table.py                   # Create *_unified tables across date ranges
├── fix_data_types.py                # Convert TEXT→DATE/TIMESTAMP, add indexes
├── PROVIDER_SETUP.md                # How to switch OpenAI/Gemini providers
├── demo_queries.txt                 # Sample NL questions for demos
├── test_clean_sql.py                # Unit test for SQL fence stripping
├── .env.example                     # Template for environment variables (no secrets)
├── requirements.txt                 # Python dependencies
├── Dockerfile                       # Container configuration
├── data/                            # CSV source files (not in git)
├── gold_standard_test_suite.json    # Test plan for evaluate_gold_standard.py
├── evaluate_gold_standard.py        # Test plan for accuracy evaluation
└── data/                            # CSV source files (not in git)
```

## Run the App

### Streamlit UI
```powershell
# Load env vars (ensure .env exists in project root)
streamlit run .\streamlit_app.py
```

Modes:
- Natural language (requires an API key for OpenAI or Gemini)
- SQL query (works without any LLM keys)

Provider selection (in your .env):
```
LLM_PROVIDER=openai   # or gemini
OPENAI_API_KEY=...
GOOGLE_API_KEY=...
```

## Utilities & Scripts

```powershell
# Import all CSVs to PostgreSQL
python .\data_upload.py

# Check database status
python .\check_db.py

# Activate virtual environment
.\venv\Scripts\Activate.ps1

# Install new dependency
pip install <package-name>
pip freeze > requirements.txt

# Deactivate virtual environment
deactivate
```

## Known Notes

1. NL mode requires an API key. If missing or OpenAI quota is exceeded (429), switch to Gemini free tier via `.env`.
2. The LLM may wrap SQL in ```sql fences; we strip these automatically before execution.
3. Only SELECT queries are allowed; non-SELECT are rejected for safety. LIMIT 50 is enforced.
