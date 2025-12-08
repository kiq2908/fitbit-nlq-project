# Import necessary packages
import os
import re
from dotenv import load_dotenv
from sqlalchemy import create_engine
import psycopg2  # noqa: F401 - ensure driver is present
from langchain_community.utilities import SQLDatabase
from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

# Setup database connection
load_dotenv()
# Load database credentials from environment variables
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME")

# Load LLM provider configuration from environment variables
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai").lower()  # openai or gemini
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# Raise errros if important database variables such as DB_USER,DB_PASSWORD,DB_NAME missing
_missing = [k for k, v in {
    "DB_USER": DB_USER,
    "DB_PASSWORD": DB_PASSWORD,
    "DB_NAME": DB_NAME,
}.items() if not v]
if _missing:
    raise RuntimeError(f"Missing required environment variables: {', '.join(_missing)}")

# Build the SQLAlchemy URL string for a PostgreSQL connection using the psycopg2 driver
db_url = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(db_url)

# Limit schema exposure to keep prompt tokens small
INCLUDED_TABLES = [
    "dailyactivity_merged_unified",
    "heartrate_seconds_merged_unified",
    "sleepday_merged_unified",
    "weightloginfo_merged_unified",
]

# Instantiate the LangChain database utility
db = SQLDatabase(
    engine=engine,
    include_tables=INCLUDED_TABLES,
    sample_rows_in_table_info=2,  # keep schema introspection compact
)

def _get_llm():
    # Create LLM instance on-demand based on LLM_PROVIDER env var (openai or gemini)
    if LLM_PROVIDER == "gemini":
        if not GOOGLE_API_KEY:
            raise RuntimeError(
                "GOOGLE_API_KEY is not set. Add it to your .env to use Gemini."
            )
        return ChatGoogleGenerativeAI(
            model=GEMINI_MODEL,
            temperature=0,
            google_api_key=GOOGLE_API_KEY
        )
    elif LLM_PROVIDER == "openai":
        if not OPENAI_API_KEY:
            raise RuntimeError(
                "OPENAI_API_KEY is not set. Add it to your .env to use OpenAI."
            )
        return ChatOpenAI(model=OPENAI_MODEL, temperature=0)
    else:
        raise RuntimeError(
            f"Unknown LLM_PROVIDER '{LLM_PROVIDER}'. Set to 'openai' or 'gemini' in .env."
        )

# This is the instructing prompt for the LLM
# The promt tells the LLM its role and the rules it must follow
system_instructions = (
    "You are a PostgreSQL expert for a Fitbit database.\n"
    "---\n"
    "[Temporal Semantic Planner (TSP) Rules]\n"
    "- The data is from 2016. For all queries, you MUST assume the 'current date' is 2016-05-13.\n"
    "- Use this assumed date to interpret relative phrases like 'yesterday' (2016-05-12) or 'last week' (the week of 2016-05-08).\n"
    "- 'Month of May' means May 2016.\n"
    "- This fulfills the function of the Temporal Semantic Planner.\n"
    "---\n"
    "[Schema-Grounded Decoding (SGD) Rules]\n"
    "- You MUST only generate SELECT statements.\n"
    "- You MUST enforce a LIMIT 50 on all queries.\n"
    "- This fulfills the function of the Schema-Grounded Decoder.\n"
    "---\n"
    "[RESPONSE FORMAT]\n"
    "Provide your response in this structured format with XML-like tags.\n"
    "<explanation>\n"
    "(Step-by-step mapping from the user's words to SQL components: tables, columns, filters, aggregations, temporal normalization)\n"
    "</explanation>\n"
    "<sql>\n"
    "(Final, executable PostgreSQL SELECT query with LIMIT 50)\n"
    "</sql>\n"
    "---\n"
    "Use PostgreSQL syntax.\n"
    "Follow the RESPONSE FORMAT strictly."
)
SCHEMA_TEXT = db.get_table_info()
# Define the full prompt template using LangChain's template class
PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        system_instructions
        + "\nHere is the database schema for the available tables (with a few sample rows):\n{schema}\n"
        + "Follow the RESPONSE FORMAT strictly; ensure the <sql> contains a valid PostgreSQL SELECT query.",
    ),
    ("human", "{question}")
])

# Below are helper functions to clean up SQL
def _ensure_limit(sql: str, limit: int = 50) -> str:
    # This is to make sure the SQL query ends with a LIMIT clause
    if re.search(r"\blimit\s+\d+\b", sql, flags=re.IGNORECASE):
        s = sql.strip()
        return s if s.endswith(";") else s + ";"
    s = sql.strip().rstrip(";")
    return f"{s} LIMIT {limit};"


def _clean_sql_response(text: str) -> str:
    # Strip markdown code blocks and other formatting from LLM response
    text = text.strip()
    
    # Remove markdown fenced code blocks: ```sql ... ``` or ``` ... ```
    # Pattern: starts with ``` (optionally followed by language), ends with ```
    if text.startswith('```'):
        lines = text.split('\n')
        
        # Remove first line if it's just the opening fence (```sql, ```SQL, ```, etc.)
        if lines[0].startswith('```'):
            lines = lines[1:]
        
        # Remove last line if it's just the closing fence
        if lines and lines[-1].strip() == '```':
            lines = lines[:-1]
        
        text = '\n'.join(lines).strip()
    
    # Remove inline backticks wrapping the entire string
    if text.startswith('`') and text.endswith('`') and text.count('`') == 2:
        text = text[1:-1].strip()
    
    return text


def get_sql(user_question: str) -> str:
    # Generate SQL from a natural language question using the LLM .
    _expl, sql = get_explanation_and_sql(user_question)
    return sql


def get_explanation_and_sql(user_question: str) -> tuple[str, str]:
    # Generate both an explanation and SQL by parsing tagged LLM output.
    # Bind the schema once to the prompt to keep runtime fast and consistent
    bound_prompt = PROMPT.partial(schema=SCHEMA_TEXT)
    llm = _get_llm()
    chain = bound_prompt | llm | StrOutputParser()
    result = chain.invoke({"question": user_question})

    text = result if isinstance(result, str) else str(result)

    # Defaults
    explanation = "No explanation was generated."
    sql = text

    # Parse tags if present
    expl_match = re.search(r"<explanation>(.*?)</explanation>", text, flags=re.DOTALL | re.IGNORECASE)
    sql_match = re.search(r"<sql>(.*?)</sql>", text, flags=re.DOTALL | re.IGNORECASE)
    if expl_match:
        explanation = expl_match.group(1).strip()
    if sql_match:
        sql = sql_match.group(1).strip()

    # Clean and enforce LIMIT
    sql = _clean_sql_response(sql)
    sql = _ensure_limit(sql, 50)
    return explanation, sql


def run_query(sql_query: str):
    #Execute raw SELECT SQL against PostgreSQL and return list of dicts or error string.
    try:
        # Defense-in-depth: reject non-SELECT
        if not sql_query.strip().lower().startswith("select"):
            return "Query rejected: only SELECT statements are allowed."

        exec_engine = create_engine(db_url)
        with exec_engine.connect() as conn:
            res = conn.exec_driver_sql(sql_query)
            rows = res.fetchall()
            cols = list(res.keys())
        return [dict(zip(cols, row)) for row in rows]
    except Exception as e:
        return f"Query failed: {e}"
