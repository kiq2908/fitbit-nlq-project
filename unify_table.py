import os
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from collections import defaultdict

# --- Configuration ---
# 1. Load environment variables from .env file
load_dotenv()

# 2. Read credentials from environment
db_user = os.getenv("DB_USER")
db_pass = os.getenv("DB_PASSWORD")
db_host = os.getenv("DB_HOST")
db_port = os.getenv("DB_PORT")
db_name = os.getenv("DB_NAME")

# 3. Create the database connection string
DB_CONNECTION_STRING = f"postgresql://{db_user}:{db_pass}@{db_host}:{db_port}/{db_name}"

# 4. Define the prefixes to remove
# These are the unique parts of your folder names
PREFIXES_TO_CLEAN = [
    "3_12_to_4_11_",
    "4_11_to_5_12_"
]

def get_table_groups(engine):
    """
    Queries the database and groups tables by their 'base name'.
    """
    table_groups = defaultdict(list)
    
    with engine.connect() as conn:
        # Query to get all user tables from the 'public' schema
        query = text("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
        """)
        result = conn.execute(query)
        
        for row in result:
            table_name = row[0]
            base_name = table_name
            
            # Check if the table has one of our prefixes
            for prefix in PREFIXES_TO_CLEAN:
                if table_name.startswith(prefix):
                    # If it does, the base name is the part *after* the prefix
                    base_name = table_name.replace(prefix, "")
                    break # Stop checking prefixes for this table
            
            # Group the full, original table name by its base name
            if base_name != table_name:
                table_groups[base_name].append(table_name)
            # This logic correctly handles tables that might only have one version
            # (e.g., '4_11_to_5_12_dailycalories_merged')
            elif any(table_name.startswith(p) for p in PREFIXES_TO_CLEAN):
                table_groups[base_name].append(table_name)
                
    return table_groups

def unify_tables(engine, table_groups):
    """
    Creates new unified tables and drops the old ones in a transaction.
    """
    # Use a transaction (engine.begin())
    # This ensures that if any step fails, the whole operation is
    # rolled back. We won't be left with half-deleted tables.
    with engine.begin() as conn:
        for base_name, old_tables in table_groups.items():
            
            # New name, e.g., "dailyactivity_merged_unified"
            unified_table_name = f"{base_name}_unified"
            print(f"Processing group: {base_name}")
            print(f"  -> Creating {unified_table_name}...")
            
            # 1. Make the script re-runnable by dropping the new table if it exists
            conn.execute(text(f"DROP TABLE IF EXISTS {unified_table_name};"))
            
            # 2. Build the 'UNION ALL' query
            # This creates a list like:
            # ["SELECT * FROM 3_12_to_4_11_dailyactivity_merged", "SELECT * FROM 4_11_to_5_12_dailyactivity_merged"]
            select_statements = [f"SELECT * FROM \"{tbl}\"" for tbl in old_tables]
            union_query = " UNION ALL ".join(select_statements)
            
            # 3. Build the full CREATE TABLE command
            create_sql = text(f"CREATE TABLE {unified_table_name} AS ( {union_query} );")
            conn.execute(create_sql)
            print(f"  -> Successfully created {unified_table_name}.")
            
            # 4. Build and run the DROP TABLE commands
            print(f"  -> Dropping old tables: {', '.join(old_tables)}")
            for old_table in old_tables:
                conn.execute(text(f"DROP TABLE \"{old_table}\";"))
            
            print(f"  -> Done with group {base_name}.\n")

# --- Main Script ---
if __name__ == "__main__":
    try:
        engine = create_engine(DB_CONNECTION_STRING)
        
        print("Connecting to database to find tables...")
        groups = get_table_groups(engine)
        
        if not groups:
            print("No tables found with the specified prefixes. Exiting.")
        else:
            print(f"Found {len(groups)} groups to unify. Starting process...\n")
            unify_tables(engine, groups)
            print("--- Unification Complete! ---")
            
    except Exception as e:
        print(f"\n--- An Error Occurred ---")
        print(f"Error: {e}")
        print("The transaction was rolled back. Your database is in its original state.")