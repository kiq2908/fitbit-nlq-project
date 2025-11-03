import os
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# ---
# ⚙️ 1. YOUR CONFIGURATION
# ---
# This is the only part you need to edit.
# Tell the script which tables and columns to convert.
#
# "table_name": [
#   {"column": "column_name", "type": "TARGET_TYPE", "index": True/False},
# ]
#
# - "type" can be DATE, TIMESTAMP, or any other SQL type.
# - "index": True will create an index on that column to make queries fast.
#
TYPE_MAPPING = {
    "dailyactivity_merged_unified": [
        {"column": "activity_date", "type": "DATE", "index": True}
    ],
    "minutesleep_merged_unified": [
        {"column": "date", "type": "TIMESTAMP", "index": True}
    ],
    "heartrate_seconds_merged_unified": [
        {"column": "time", "type": "TIMESTAMP", "index": True}
    ],
    "weightloginfo_merged_unified": [
        {"column": "date", "type": "TIMESTAMP", "index": True}
    ],
    
    # --- ADD YOUR OTHER TABLES HERE ---
    # Example for other tables (you'll need to confirm column names)
    #
    # "dailycalories_merged_unified": [
    #     {"column": "activityday", "type": "DATE", "index": True}
    # ],
    # "dailysteps_merged_unified": [
    #     {"column": "activityday", "type": "DATE", "index": True}
    # ],
    # "hourlycalories_merged_unified": [
    #     {"column": "activityhour", "type": "TIMESTAMP", "index": True}
    # ],
    # "hourlysteps_merged_unified": [
    #     {"column": "activityhour", "type": "TIMESTAMP", "index": True}
    # ]
}

# ---
# 🐍 2. SCRIPT LOGIC (No need to edit below)
# ---

# Load environment variables
load_dotenv()
db_user = os.getenv("DB_USER")
db_pass = os.getenv("DB_PASSWORD")
db_host = os.getenv("DB_HOST")
db_port = os.getenv("DB_PORT")
db_name = os.getenv("DB_NAME")

DB_CONNECTION_STRING = f"postgresql://{db_user}:{db_pass}@{db_host}:{db_port}/{db_name}"

def fix_data_types(engine, mapping):
    """
    Loops through the TYPE_MAPPING and applies an ALTER TABLE
    command for each entry in a single transaction.
    """
    # Run all commands in a single transaction.
    # If one fails (e.g., bad data), all changes are rolled back.
    with engine.begin() as conn:
        for table_name, columns in mapping.items():
            print(f"--- Processing Table: {table_name} ---")
            
            for item in columns:
                col_name = item["column"]
                target_type = item["type"]
                create_index = item.get("index", False) # Default to False if not set

                # --- 1. Alter Column Type ---
                print(f"  -> Altering '{col_name}' to {target_type}...")
                
                # We use :: to CAST the old value.
                # This is the "USING" clause.
                alter_sql = text(f"""
                    ALTER TABLE {table_name}
                    ALTER COLUMN {col_name} TYPE {target_type}
                    USING ({col_name}::{target_type});
                """)
                
                try:
                    conn.execute(alter_sql)
                    print(f"     Success.")
                except Exception as e:
                    print(f"     FAILED to alter {table_name}.{col_name}: {e}")
                    # This exception will cause the transaction to roll back.
                    raise
                
                # --- 2. Create Index ---
                if create_index:
                    index_name = f"idx_{table_name}_{col_name}"
                    print(f"  -> Creating index '{index_name}'...")
                    
                    # Drop index if it exists first, to make script re-runnable
                    conn.execute(text(f"DROP INDEX IF EXISTS {index_name};"))
                    
                    create_index_sql = text(f"""
                        CREATE INDEX {index_name}
                        ON {table_name} ({col_name});
                    """)
                    
                    try:
                        conn.execute(create_index_sql)
                        print(f"     Success.")
                    except Exception as e:
                        print(f"     FAILED to create index on {table_name}.{col_name}: {e}")
                        raise
            
            print(f"--- Finished Table: {table_name} ---\n")

# --- Main Script ---
if __name__ == "__main__":
    if not TYPE_MAPPING:
        print("TYPE_MAPPING is empty. Please edit the script to define conversions.")
        exit()

    try:
        engine = create_engine(DB_CONNECTION_STRING)
        
        print("Connecting to database to fix data types...")
        fix_data_types(engine, TYPE_MAPPING)
        print("--- Data Type Conversion Complete! ---")
            
    except Exception as e:
        print(f"\n--- An Error Occurred ---")
        print("The transaction was rolled back. Your database is in its original state.")
        print(f"Error details: {e}")