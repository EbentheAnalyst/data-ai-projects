# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------------
# Setup: define widgets to capture procedure parameters
# ------------------------------------------------------------------
dbutils.widgets.text("TableName", "", "Name of the source table")
dbutils.widgets.text("NewCutoffTime", "", "Source system cutoff timestamp (ISO format)")

# COMMAND ----------
# ------------------------------------------------------------------
# Retrieve and cast widget values
# ------------------------------------------------------------------
table_name = dbutils.widgets.get("TableName")
new_cutoff_str = dbutils.widgets.get("NewCutoffTime")

# COMMAND ----------
# Convert the cutoff string to a Spark timestamp expression.
# If the widget is empty or unparsable, the procedure will fail later.
# Users should supply an ISO‑8601 timestamp, e.g. "2023-07-15T12:34:56.123456".
# ------------------------------------------------------------------
if not table_name:
    raise ValueError("TableName widget must not be empty.")

# COMMAND ----------
if not new_cutoff_str:
    raise ValueError("NewCutoffTime widget must not be empty.")

# COMMAND ----------
# ------------------------------------------------------------------
# Prepare a safe timestamp literal for the INSERT statement.
# Spark SQL can parse the string with `timestamp` cast.
# ------------------------------------------------------------------
new_cutoff_ts_literal = f"timestamp('{new_cutoff_str}')"

# COMMAND ----------
# ------------------------------------------------------------------
# Capture the current table version (for possible rollback)
# ------------------------------------------------------------------
try:
    # Get the most recent version timestamp from the table's HISTORY.
    # This will be used to restore the table if the INSERT fails.
    hist_row = spark.sql("DESCRIBE HISTORY Integration.Lineage LIMIT 1").collect()[0]
    restore_timestamp = hist_row["timestamp"]
except Exception:
    # If history is unavailable (e.g., table does not exist), skip rollback.
    restore_timestamp = None

# COMMAND ----------
# ------------------------------------------------------------------
# Perform the INSERT and retrieve the generated LineageKey
# ------------------------------------------------------------------
try:
    # Insert a new lineage row. The [Data Load Completed] column is set to NULL,
    # [Was Successful] to 0 (false) as per the original procedure logic.
    spark.sql(f"""
        INSERT INTO Integration.Lineage
            (`Data Load Started`, `Table Name`, `Data Load Completed`, `Was Successful`, `Source System Cutoff Time`)
        VALUES
            (current_timestamp(), '{table_name}', NULL, 0, {new_cutoff_ts_literal})
    """)

    # After the insert, fetch the most recent LineageKey for the same table
    # and the exact Data Load Started timestamp.
    lineage_df = spark.sql(f"""
        SELECT `Lineage Key` AS LineageKey
        FROM Integration.Lineage
        WHERE `Table Name` = '{table_name}'
          AND `Data Load Started` = (
                SELECT MAX(`Data Load Started`)
                FROM Integration.Lineage
                WHERE `Table Name` = '{table_name}'
          )
        ORDER BY LineageKey DESC
        LIMIT 1
    """)

    # Display (or otherwise return) the lineage key.
    display(lineage_df)

except Exception as e:
    # ------------------------------------------------------------------
    # If something went wrong, attempt to roll back the Delta table
    # to the version captured before the INSERT.
    # ------------------------------------------------------------------
    if restore_timestamp is not None:
        spark.sql(f"RESTORE TABLE Integration.Lineage TO TIMESTAMP AS OF '{restore_timestamp}'")
        print("Rollback: Integration.Lineage restored to previous version.")
    else:
        print("Rollback not possible: no history information available.")
    # Re‑raise the original exception to surface the error.
    raise e
