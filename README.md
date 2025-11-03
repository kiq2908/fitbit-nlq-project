# Fitbit NL-to-SQL Project

This project implements the system described in the "Natural Language Querying for Personal Fitbit Data" proposal.

## Setup

1.  Clone this repository.
2.  Create a `.env` file in the root directory and fill in your database credentials.
3.  Download the Kaggle Fitbit dataset from the following [link](https://drive.google.com/file/d/1m-PnM3kr6BIOEI0bEunp2ZksKvelJhUT/view?usp=sharing), unzip it, copy the data file and place the it into the `/fitbit-nlq-project` directory.
4.  Run `docker-compose up --build -d` to start the database and application services.
5.  Exec into the app container to run scripts:
    ```bash
    docker-compose exec app bash
    ```
6.  Run the data processing pipeline:
    ```bash
    python import_data.py
    python unify_tables.py
    python fix_data_types.py
    ```