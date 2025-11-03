import os
import pandas as pd
from sqlalchemy import create_engine
from dotenv import load_dotenv
import re

# 1. Load environment variables from .env file
load_dotenv()

# 2. Read credentials from environment
db_user = os.getenv("DB_USER")
db_pass = os.getenv("DB_PASSWORD")
db_host = os.getenv("DB_HOST", "localhost")  # default fallback
db_port = os.getenv("DB_PORT", "5432")        # default fallback
db_name = os.getenv("DB_NAME")

# 3. Validate required credentials
_required = {
    "DB_USER": db_user,
    "DB_PASSWORD": db_pass,
    "DB_NAME": db_name,
}
_missing = [k for k, v in _required.items() if not v]
if _missing:
    raise RuntimeError(f"Missing required environment variables in .env: {', '.join(_missing)}")

# 4. Create the database connection string
# This is done safely in memory, not hardcoded
DB_CONNECTION_STRING = f"postgresql://{db_user}:{db_pass}@{db_host}:{db_port}/{db_name}"

# 5. Set the path to your TOP-LEVEL data folder
CSV_DIRECTORY = 'data'

# --- Helper function to create a clean, unique table name ---
def create_table_name(file_path, base_dir):
    """
    Creates a unique, clean table name from the file path.
    Example: 'data/mturkfitbit_export_3.12.16-4.11.16/Fitabase Data 3.12.16-4.11.16/dailyActivity_merged.csv'
    Becomes: 'mturkfitbit_export_3_12_16_4_11_16_fitabase_data_3_12_16_4_11_16_dailyactivity_merged'
    """
    # Get the relative path from the base 'data' directory
    rel_path = os.path.relpath(file_path, base_dir)
    
    # Remove file extension (.csv)
    name_without_ext = os.path.splitext(rel_path)[0]
    
    # Replace slashes and other non-alphanumeric chars with underscores
    # (e.g., 'folder/file' -> 'folder_file')
    # (e.g., '3.12.16-4.11.16' -> '3_12_16_4_11_16')
    clean_name = re.sub(r'[^a-zA-Z0-9_]+', '_', name_without_ext)
    
    # Convert to lowercase
    return clean_name.lower()

# --- Function to Read and Upload a Single CSV ---
def upload_csv_to_postgres(file_path, table_name, engine):
    """Upload a single CSV file to PostgreSQL as a table."""
    print(f"Processing {file_path}...")
    try:
        # 1. Read the CSV into a Pandas DataFrame
        df = pd.read_csv(file_path)

        # 2. Pre-process Column Names (PostgreSQL best practice)
        df.columns = df.columns.str.lower().str.replace('[^a-zA-Z0-9_]+', '_', regex=True)

        # 3. Write the DataFrame to PostgreSQL
        df.to_sql(
            table_name,
            engine,
            if_exists='replace',  # Drops table if it exists and creates new one
            index=False
        )
        print(f"SUCCESS: Data imported into table '{table_name}' with {len(df)} rows.")

    except Exception as e:
        print(f"ERROR processing {file_path} -> {table_name}: {e}")

# --- Main Script ---
if __name__ == '__main__':
    print("Starting data import process...")
    try:
        engine = create_engine(DB_CONNECTION_STRING)
        
        # Use os.walk() to go through all folders and files
        # root = current folder being scanned
        # dirs = sub-folders in root
        # files = files in root
        for root, dirs, files in os.walk(CSV_DIRECTORY):
            for filename in files:
                if filename.endswith('.csv'):
                    
                    full_path = os.path.join(root, filename)
                    
                    # Create a unique table name based on folder and file
                    table_name = create_table_name(full_path, CSV_DIRECTORY)
                    
                    upload_csv_to_postgres(full_path, table_name, engine)
        
        print("All files processed.")

    except Exception as e:
        print(f"Failed to connect to database: {e}")
        print("Please check your .env file and ensure PostgreSQL is running.")
