# Databricks notebook source
# COMMAND ----------
# -----------------------------------------------------------
# Setup: define input widget for the target table name
# -----------------------------------------------------------
dbutils.widgets.text("TableName", "", "Name of the table to retrieve the ETL cutoff time for")
table_name = dbutils.widgets.get("TableName")

# COMMAND ----------
# -----------------------------------------------------------
# Retrieve the cutoff time from the Integration.ETL_Cutoff table
# -----------------------------------------------------------
# NOTE: The original T‑SQL procedure used EXECUTE AS OWNER and SET XACT_ABORT ON,
# which have no equivalents in Databricks. Those statements are omitted.
try:
    # Query the cutoff time; use backticks for identifiers that contain spaces
    cutoff_df = spark.sql(f"""
        SELECT `Cutoff Time` AS CutoffTime
        FROM Integration.`ETL Cutoff`
        WHERE `Table Name` = '{table_name}'
    """)

    # Check whether a row was returned
    if cutoff_df.rdd.isEmpty():
        # No matching row – raise an exception to mimic the original THROW
        raise ValueError(f"Invalid ETL table name: '{table_name}'")
    
    # Retrieve the cutoff time value (assumes a single row)
    cutoff_time = cutoff_df.collect()[0]["CutoffTime"]
    
    # Display the result (mirrors the SELECT in the original procedure)
    display(cutoff_df)

    # In T‑SQL the procedure returns 0 on success; we expose the same information
    result_code = 0

except Exception as e:
    # Mimic the THROW/RETURN -1 behavior from the original procedure
    print(str(e))
    # Optionally stop notebook execution with an error code
    dbutils.notebook.exit("-1")
    result_code = -1
