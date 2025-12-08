# Import necessary packages
import os
import streamlit as st
import pandas as pd
from nlq_brain import get_sql, get_explanation_and_sql, run_query

st.set_page_config(page_title='Fitbit NLQ (MVP)', layout='wide')
st.title('Fitbit Natural Language Query (MVP)')

# Determine if NL mode is available (requires OpenAI key)
# If not use mode SQL Query
has_openai_key = bool(os.getenv("OPENAI_API_KEY"))
mode_options = ["Natural language", "SQL query"] if has_openai_key else ["SQL query"]
default_mode_index = 0 if has_openai_key else 0

# Display a message if OpenAI key is missing
mode = st.radio("Input mode", mode_options, index=default_mode_index, horizontal=True)
if not has_openai_key:
    st.info("OpenAI key not found in environment. Natural language mode is disabled. Add OPENAI_API_KEY to .env to enable it.")

# This is the form to take user's inputs.
# Can either be in the form of natural language or SQL query
# The from is submitted when button is pressed
with st.form("nlq_form", clear_on_submit=False):
    if mode == "Natural language":
        user_question = st.text_input("Ask a question about your 2016 Fitbit data:")
        sql_input = None
    else:
        sql_input = st.text_area("Enter a SELECT SQL query to run:", height=120, placeholder="e.g., SELECT count(*) FROM dailyactivity_merged_unified;")
        user_question = None
    submitted = st.form_submit_button("Submit")

# Code logic if the "Submit" button pressed
if submitted:
    # Natural language mode
    if mode == "Natural language":
        # Give a warning if user submits an empty question
        if not user_question:
            st.warning("Please enter a question.")
        else:
            with st.spinner('Translating your question and generating an explanation...'):
                try:
                    # Call get_explanation_and_sql to get the LLM's reasoning and a SQL querry to answer user's question
                    explanation, generated_sql = get_explanation_and_sql(user_question)
                except Exception as e:
                    st.error(f"Failed to generate SQL: {e}")
                    generated_sql = None
                    explanation = None
            
            # Proceed if the LLM return sql
            if generated_sql:
                # Explainable Answer (LLM Reasoning) 
                if explanation:
                    st.subheader('Explainable Answer (LLM Reasoning)')
                    st.markdown(explanation)

                # Auditable SQL 
                st.subheader('Explainable Answer (Generated SQL)')
                st.code(generated_sql, language='sql')

                # Schema-Grounded Decoding (SGD) Filter 
                # As per our proposal, this layer enforces read-only (SELECT-only) operations
                # and prevents DDL/DML commands.
                bad_ops = ('drop', 'delete', 'insert', 'update', 'alter', 'truncate')
                if any(op in generated_sql.lower() for op in bad_ops):
                    st.error('Query rejected by Schema-Grounded Decoding (SGD) filter: Only SELECT statements are allowed.')
                else:
                    with st.spinner('Running query...'):
                        results = run_query(generated_sql)

                    if isinstance(results, str):
                        st.error(results)
                    elif not results:
                        st.warning('Query returned no results.')
                    # Proceeds here if the sql querry result isn't empty or error
                    else:
                        df = pd.DataFrame(results)
                        st.dataframe(df, use_container_width=True)

                        # Result Formatting Shell: single value convenience
                        if df.shape == (1, 1):
                            value = df.iat[0, 0]
                            st.success(f'Your result is: {value}')
    else:  # SQL query mode
        # Give a warning if user submits an empty question
        if not sql_input:
            st.warning("Please enter a SQL query.")
        else:
            # --- Schema-Grounded Decoding (SGD) Filter ---
            # As per our proposal, this layer enforces read-only (SELECT-only) operations
            # and prevents DDL/DML commands.
            bad_ops = ('drop', 'delete', 'insert', 'update', 'alter', 'truncate')
            if any(op in sql_input.lower() for op in bad_ops):
                st.error('Query rejected by Schema-Grounded Decoding (SGD) filter: Only SELECT statements are allowed.')
            else:
                with st.spinner('Running query...'):
                    results = run_query(sql_input)

                if isinstance(results, str):
                    st.error(results)
                elif not results:
                    st.warning('Query returned no results.')
                # Proceeds here if the sql querry result isn't empty or error
                else:
                    df = pd.DataFrame(results)
                    st.dataframe(df, use_container_width=True)

                    if df.shape == (1, 1):
                        value = df.iat[0, 0]
                        st.success(f'Your result is: {value}')

with st.expander('Show Visualization (Coming Soon)'):
    st.write('This is where charts will be auto-generated based on the query.')
