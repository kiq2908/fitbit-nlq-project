# This is a quick script to check what tables exist in the database

# Required packages
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text

# Get login credentials from enviroment variable
load_dotenv()

db_user = os.getenv("DB_USER")
db_pass = os.getenv("DB_PASSWORD")
db_host = os.getenv("DB_HOST", "localhost")
db_port = os.getenv("DB_PORT", "5432")
db_name = os.getenv("DB_NAME")

# Create connection string
DB_CONNECTION_STRING = f"postgresql://{db_user}:{db_pass}@{db_host}:{db_port}/{db_name}"

engine = create_engine(DB_CONNECTION_STRING)
inspector = inspect(engine)

print("=== Tables in fitbit_project_db ===\n")
tables = inspector.get_table_names()

with engine.connect() as conn:
    for table in sorted(tables):
        # Get row count
        result = conn.execute(text(f"SELECT COUNT(*) FROM {table}"))
        count = result.scalar()
        print(f"  {table:<50} {count:>10} rows")

print(f"\nTotal tables: {len(tables)}")
