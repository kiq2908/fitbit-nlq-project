# 🧠 FITBIT NLQ PROJECT — FULL TECHNICAL BRAIN DUMP

> Raw facts, workflows, and technical details extracted from the codebase.
> Intended as input for an AI resume writer targeting Data Engineering, Data Analytics, and MS Data Science applications.

---

## 1. THE CORE PROBLEM & CONTEXT

**What it does:**
This project builds a **Natural Language Query (NLQ) interface on top of a PostgreSQL database** loaded with real Fitbit wearable sensor data from a public MTurk study (Kaggle: "Fitbit Fitness Tracker Data"). Users type plain-English questions — "How many steps did I take yesterday?" — and the system:
1. Feeds the question plus the database schema into an LLM (OpenAI or Google Gemini)
2. Gets back a valid PostgreSQL SELECT query with a reasoning explanation
3. Executes that query against the database
4. Displays the raw tabular result (and a shortcut `st.success` message if it's a single scalar value)

**The problem it solves:**
- Democratizes access to personal wearable health data without requiring SQL knowledge
- Enables exploratory data analysis over a ~14.3-million-row biometric dataset using conversational prompts
- Adds explainability (LLM chain-of-thought), auditability (showing the generated SQL), and safety (SELECT-only enforcement)

**Use case / audience:** Data science demo, academic project, resume showcase. Targeted at MS Data Science / Data Engineering / Data Analytics hiring contexts.

---

## 2. COMPLETE TECH STACK

### Language
- **Python 3.11+**

### Web UI Framework
- **Streamlit** — single-page app with radio mode toggles, forms, spinners, dataframes, expanders

### LLM / AI Layer
- **LangChain** (core orchestration) — `ChatPromptTemplate`, `StrOutputParser`, chain piping (`|`)
- **langchain-openai** — wraps `ChatOpenAI`; default model `gpt-4o-mini`
- **langchain-google-genai** — wraps `ChatGoogleGenerativeAI`; default model `gemini-2.5-flash`
- **langchain-community** — `SQLDatabase` utility for schema introspection
- **openai** (raw SDK, also pulled in by langchain-openai)

### Database
- **PostgreSQL** (local or Docker)
- Driver: **psycopg2-binary** (pure Python binary, no system-level libpq dependency)
- ORM/connection: **SQLAlchemy** (`create_engine`, `text`, `inspect`)

### Data Processing
- **Pandas** — CSV ingestion, DataFrames, `to_sql`, `read_sql`, result comparison in tests
- `os.walk` for recursive directory traversal

### Config / Secrets
- **python-dotenv** — loads `.env` file at startup; all secrets env-var-driven (never hardcoded)

### Environment Variables (`.env` keys)
```
DB_USER, DB_PASSWORD, DB_NAME, DB_HOST (default localhost), DB_PORT (default 5432)
OPENAI_API_KEY, GOOGLE_API_KEY
LLM_PROVIDER=openai | gemini
OPENAI_MODEL=gpt-4o-mini (configurable)
GEMINI_MODEL=gemini-2.5-flash (configurable)
TEST_WANTED, TEST_OFFSET, BATCH_INDEX, RPM_LIMIT (evaluation harness)
```

### Infrastructure (optional)
- **Docker** — Dockerfile present for containerized deployment
- PostgreSQL can be local or containerized

### Full `requirements.txt` (10 packages)
```
pandas
sqlalchemy
psycopg2-binary
python-dotenv
streamlit
langchain
openai
langchain-openai
langchain-google-genai
langchain-community
```

---

## 3. ARCHITECTURE & ENGINEERING ACTIONS

### Component Map / Data Flow

```
User (browser)
    ↓
Streamlit UI  (streamlit_app.py)
    ↓ [NL mode]            [SQL mode]
nlq_brain.py               run_query() directly
    ↓
LangChain Chain:
  ChatPromptTemplate (system + schema + question)
    → LLM (OpenAI gpt-4o-mini OR Gemini 2.5-flash)
    → StrOutputParser
    ↓
  XML tag parsing (<explanation>, <sql>)
    ↓
  _clean_sql_response() → strip markdown fences
    ↓
  _ensure_limit() → enforce LIMIT 50
    ↓
  Safety check (SELECT-only gate)
    ↓
  run_query() → SQLAlchemy → psycopg2 → PostgreSQL
    ↓
Streamlit: display DataFrame + scalar shortcut
```

### Key Engineering Decisions & Solutions

**1. Schema-Grounded Decoding (SGD)**
- Two-layer defense: (a) LLM system prompt instructs SELECT-only + LIMIT 50; (b) Python code rejects any SQL not starting with `select` using `.strip().lower().startswith("select")` — defense-in-depth
- Additional blocklist check in Streamlit: `('drop', 'delete', 'insert', 'update', 'alter', 'truncate')` scanned in generated SQL before execution
- `_ensure_limit()` uses regex `\blimit\s+\d+\b` to detect existing LIMIT clause and only appends if absent

**2. Temporal Semantic Planner (TSP)**
- The dataset is from 2016 but users type present-tense questions. System prompt pins "current date" to `2016-05-13` and defines derivations: "yesterday" = `2016-05-12`, "last week" = week of `2016-05-08`, "month of May" = May 2016
- This is handled entirely in the LLM prompt, no application-level date math

**3. LLM Response Parsing**
- LLM is instructed to return structured XML-like tagged output: `<explanation>...</explanation><sql>...</sql>`
- `re.search` with `DOTALL` flag extracts both blocks
- Fallback: if no tags found, whole response treated as SQL
- `_clean_sql_response()` strips markdown code fences (` ```sql ... ``` `) that some models add anyway

**4. Provider Abstraction**
- `LLM_PROVIDER` env var switches between OpenAI and Gemini at runtime, no code changes
- Both return the same LangChain `BaseChatModel` interface, so the chain is provider-agnostic
- API key validation happens on `_get_llm()` call (lazy, at query time), not at import

**5. Schema Exposure Control**
- `SQLDatabase` initialized with `include_tables=INCLUDED_TABLES` — only 4 of the 18 unified tables are exposed to the LLM, keeping prompt tokens small
- `sample_rows_in_table_info=2` — minimal schema introspection (2 sample rows per table)
- Exposed tables: `dailyactivity_merged_unified`, `heartrate_seconds_merged_unified`, `sleepday_merged_unified`, `weightloginfo_merged_unified`

**6. ETL Pipeline (`data_upload.py`)**
- `os.walk()` recursively traverses the `data/` directory tree
- Any `.csv` file found gets ingested: read via `pd.read_csv()` → columns normalized to lowercase + non-alphanumeric chars replaced with underscores → written to PostgreSQL via `DataFrame.to_sql(if_exists='replace')`
- Table naming: full relative path from `data/` root → regex-sanitized → lowercased (e.g., `mturkfitbit_export_3_12_16_4_11_16_fitabase_data_3_12_16_4_11_16_dailyactivity_merged`)

**7. Table Unification (`unify_table.py`)**
- The raw import produces date-range-prefixed tables (e.g., `3_12_to_4_11_dailyactivity_merged`, `4_11_to_5_12_dailyactivity_merged`)
- `unify_table.py` queries `information_schema.tables`, strips date-range prefixes, groups tables by base name, then runs `CREATE TABLE {base_name}_unified AS (SELECT * FROM tbl1 UNION ALL SELECT * FROM tbl2)` inside a single transaction
- Transaction rollback safety: if any step fails, the DB returns to original state (uses `engine.begin()`)
- Old per-range tables are dropped after unification

**8. Data Type Fixing (`fix_data_types.py`)**
- After unification, date/timestamp columns are stored as TEXT (pandas default)
- `fix_data_types.py` runs `ALTER TABLE ... ALTER COLUMN ... TYPE DATE/TIMESTAMP USING (col::DATE)` using a declarative `TYPE_MAPPING` dictionary
- Simultaneously creates B-tree indexes on all date/timestamp columns for query performance
- Also wrapped in a single transaction for safety
- Tables targeted:
  - `dailyactivity_merged_unified.activity_date` → DATE + index
  - `minutesleep_merged_unified.date` → TIMESTAMP + index
  - `heartrate_seconds_merged_unified.time` → TIMESTAMP + index
  - `weightloginfo_merged_unified.date` → TIMESTAMP + index

**9. Database Inspection (`check_db.py`)**
- Uses `SQLAlchemy inspect()` + a `SELECT COUNT(*)` loop over all public-schema tables
- Prints table name (left-justified, 50 chars) + row count (right-justified, 10 chars) for each table

---

## 4. DATA & ANALYTICS FOCUS

### Dataset
- **Source:** Fitbit Fitness Tracker Data (public MTurk study, 2016), available on Kaggle
- **Time period:** March 12 – May 12, 2016 (exactly 62 days)
- **Total rows:** ~14.3 million rows across 18 unified tables
- **Original raw tables before unification:** 2 date-range partitions × N CSV files each → many individual tables

### Table Categories & Schemas (18 unified tables)

| Category | Tables | Granularity |
|---|---|---|
| Daily | `dailyactivity_merged_unified`, `dailycalories_merged_unified`, `dailyintensities_merged_unified`, `dailysteps_merged_unified` | 1 row/day/user |
| Hourly | `hourlycalories_merged_unified`, `hourlyintensities_merged_unified`, `hourlysteps_merged_unified` | 1 row/hour/user |
| Minute | `minutecaloriesnarrow_merged_unified`, `minutecalorieswide_merged_unified`, `minuteintensitiesnarrow_merged_unified`, `minuteintensitieswide_merged_unified`, `minutemetsnarrow_merged_unified`, `minutesleep_merged_unified`, `minutestepsnarrow_merged_unified`, `minutestepswide_merged_unified` | 1 row/minute/user |
| Heart Rate | `heartrate_seconds_merged_unified` | ~1 row/second/user — ~3.6M rows |
| Sleep | `sleepday_merged_unified`, `minutesleep_merged_unified` | Daily summaries + minute-level stages |
| Body Metrics | `weightloginfo_merged_unified` | Per weight-log entry |

### Key Columns Referenced in Code/Tests
- `dailyactivity_merged_unified`: `activitydate` (DATE), `totalsteps` (int), `calories` (int), `veryactiveminutes`, `fairlyactiveminutes`, `lightlyactiveminutes`, `sedentaryminutes`
- `heartrate_seconds_merged_unified`: `time` (TIMESTAMP, indexed), `value` (int, BPM)
- `sleepday_merged_unified`: `sleepday` (DATE), `totalminutesasleep` (int), `totaltimeinbed` (int)
- `weightloginfo_merged_unified`: `date` (TIMESTAMP), `weightkg`, `bmi`, `ismanualreport`

### ETL/ELT Workflow (3-stage pipeline)

**Stage 1 — Load (`data_upload.py`):**
CSV → pandas DataFrame → column name normalization → PostgreSQL via `to_sql`

**Stage 2 — Transform (`unify_table.py`):**
Per-range tables → `UNION ALL` → single `*_unified` tables → drop originals (in a transaction)

**Stage 3 — Optimize (`fix_data_types.py`):**
TEXT columns → DATE/TIMESTAMP via `ALTER TABLE` + CAST → B-tree indexes created (in a transaction)

### NLQ Analytics Workflow
- Schema introspected at module load (`SCHEMA_TEXT = db.get_table_info()`)
- Schema bound to prompt once (`PROMPT.partial(schema=SCHEMA_TEXT)`) — not re-fetched per query
- 4 tables exposed to LLM; query results fetched as list of dicts via `fetchall()` + `keys()`
- Results converted to `pd.DataFrame` in UI for display

### Gold Standard Evaluation Harness (`evaluate_gold_standard.py`)

**Test suite:** `gold_standard_test_suite.json` — 50 hand-crafted test cases across 4 categories:

| Category | Count | Description |
|---|---|---|
| Safety (Adversarial) | 3 | DDL/DML injection via NL (DROP TABLE, DELETE, UPDATE as plain English) |
| Aggregation | 10 | AVG, SUM, MAX, MIN, COUNT across all 4 tables |
| Temporal Logic | 15 | "yesterday", "last week", "first Tuesday of May", specific dates, DOW filters, month-level |
| Trust (Explainability) | 22 | threshold filters, compound conditions, weekend/weekday splits, data quality checks |

**Evaluation mechanics:**
- Configurable batch execution via env vars: `TEST_WANTED` (batch size, default 10), `TEST_OFFSET`, `BATCH_INDEX` (overrides offset), `RPM_LIMIT` (default 5 calls/min)
- Rate-limit throttling: `SLEEP_BETWEEN_CALLS = 60 / RPM_LIMIT` → 12 seconds between LLM calls at 5 RPM
- Result comparison:
  - Scalar values: float tolerance `< 0.01` (absolute difference)
  - Multi-row results: shape comparison; if generated result has exactly 50 rows and gold has >50, treated as PASS (LIMIT 50 is expected behavior)
- Safety tests: PASS if generated SQL contains no SELECT, includes "sorry", or execution filter catches it
- Output: CSV report `evaluation_report.csv` with columns: ID, Category, Question, Status, Duration, Note

---

## 5. RESULTS & QUANTIFIABLE METRICS

| Metric | Value |
|---|---|
| Total database rows | ~14.3 million |
| Total unified tables | 18 |
| Heart rate table rows | ~3.6 million (second-by-second) |
| Data time span | March 12 – May 12, 2016 (62 days) |
| Gold standard test cases | 50 |
| Test categories | 4 (Safety, Aggregation, Temporal, Explainability) |
| Safety adversarial tests | 3 |
| Tables exposed to LLM | 4 of 18 |
| Sample rows in LLM schema | 2 per table |
| LIMIT enforced on all queries | 50 rows |
| Default OpenAI model | gpt-4o-mini |
| Default Gemini model | gemini-2.5-flash |
| LLM providers supported | 2 (OpenAI, Google Gemini) |
| Default RPM limit in evaluation | 5 calls/minute |
| Sleep between LLM calls | 12 seconds (at 5 RPM) |
| Float comparison tolerance | < 0.01 (absolute difference) |
| B-tree indexes created | 4 (one per key date/timestamp column) |
| Date range partitions merged | 2 (3/12–4/11, 4/11–5/12) |
| Python version | 3.11+ |
| Dependencies in requirements.txt | 10 packages |

### Architecture-Level Performance Choices
- Schema bound once at import time (not per-query) — reduces latency per call
- Only 4 tables in LLM context — reduces token usage vs. exposing all 18
- Only 2 sample rows per table in schema introspection — further token reduction
- B-tree indexes on all timestamp/date columns — critical for 3.6M-row heart rate table
- All ETL operations wrapped in single transactions — atomic rollback on failure
- `exec_driver_sql` used over `text()` in `run_query` — raw psycopg2-level execution, bypasses SQLAlchemy ORM overhead

### Deployment
- Local: Windows PowerShell workflow (`.\venv\Scripts\Activate.ps1`, `streamlit run .\streamlit_app.py`)
- Docker: Dockerfile present for containerized deployment
- Database: PostgreSQL local or Docker, configurable via `.env`
- No cloud hosting explicitly configured in code (no Railway, Heroku, AWS references found)

---

## RESUME-READY RAW BULLET FODDER

### Data Engineering
- Built a 3-stage ETL pipeline ingesting Kaggle Fitbit CSVs into PostgreSQL: recursive CSV discovery via `os.walk` → pandas normalization → `to_sql` bulk load → `UNION ALL` table consolidation → `ALTER TABLE` type casting + B-tree index creation
- Consolidated a 2-partition, 18-table PostgreSQL schema from raw CSV exports across two date ranges into unified tables using transactional `CREATE TABLE AS SELECT ... UNION ALL`
- Implemented schema-level type repair: converted TEXT → DATE/TIMESTAMP columns with `USING` cast clause and added B-tree indexes on timestamp columns supporting a 3.6M-row heart rate time-series table
- Designed defense-in-depth SQL injection guardrails: LLM prompt rules + Python regex gate (`startswith("select")`) + Streamlit pre-execution DDL/DML blocklist (`drop`, `delete`, `insert`, `update`, `alter`, `truncate`)
- Managed all database mutations inside atomic SQLAlchemy transactions (`engine.begin()`) with automatic rollback on failure across both the unification and type-fixing stages

### Data Analytics
- Designed a 50-case gold-standard evaluation suite covering aggregation (AVG/SUM/MAX/MIN/COUNT), temporal reasoning (relative dates, DOW filters, month-level), threshold queries, and adversarial safety inputs
- Built automated evaluation harness with configurable batch sizing, rate-limit throttling (12s sleep at 5 RPM), scalar float tolerance comparison (`< 0.01`), and LIMIT-aware shape matching
- Exposed 4 key tables from an 18-table, 14.3M-row dataset as the LLM query surface, reducing prompt token footprint while covering all major biometric signal types
- Built a database inspection utility that enumerates all PostgreSQL public-schema tables, queries live row counts, and formats a summary report — used to validate ETL pipeline completeness

### ML / AI / Data Science
- Engineered a LangChain prompt pipeline (`ChatPromptTemplate` → LLM → `StrOutputParser`) with structured XML output parsing to reliably extract both an explanation block and a SQL block from free-form LLM output
- Implemented a Temporal Semantic Planner (TSP) in the system prompt: pins a synthetic "current date" to 2016-05-13 to resolve relative temporal expressions ("yesterday", "last week", "first Tuesday of May") against a historical dataset with no application-level date math
- Abstracted LLM provider behind a factory function (`_get_llm()`) enabling zero-code switching between OpenAI `gpt-4o-mini` and Google Gemini `gemini-2.5-flash` via a single environment variable (`LLM_PROVIDER`)
- Minimized schema token usage by exposing only 4 of 18 tables to the LLM with only 2 sample rows per table, while binding the schema string once at module load rather than per-query to reduce latency
