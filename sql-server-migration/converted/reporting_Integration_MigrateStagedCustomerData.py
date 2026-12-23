# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: define constants and retrieve the lineage key needed for the migration
# ------------------------------------------------------------
# Define the sentinel end-of-time value (used to identify open records)
END_OF_TIME = '9999-12-31 23:59:59.9999999'  # equivalent to T‑SQL datetime2 literal

# COMMAND ----------
# Retrieve the latest pending lineage key for the Customer table
lineage_key_df = spark.sql("""
    SELECT `Lineage Key` AS lineage_key
    FROM Integration.Lineage
    WHERE `Table Name` = 'Customer' AND `Data Load Completed` IS NULL
    ORDER BY `Lineage Key` DESC
    LIMIT 1
""")
if lineage_key_df.count() == 0:
    print("No pending lineage entry found for Customer. Exiting.")
    dbutils.notebook.exit("No pending lineage.")
else:
    lineage_key = lineage_key_df.collect()[0]["lineage_key"]

# COMMAND ----------
# ------------------------------------------------------------
# Capture history timestamps for rollback (Delta tables are versioned)
# ------------------------------------------------------------
# Store the latest version timestamp for each table we will modify.
# In case of failure we will restore to these timestamps.
history_timestamps = {}
for tbl in ["Dimension.Customer", "Integration.Lineage", "Integration.`ETL Cutoff`"]:
    try:
        ts = spark.sql(f"DESCRIBE HISTORY {tbl} LIMIT 1").collect()[0]["timestamp"]
        history_timestamps[tbl] = ts
    except Exception:
        # If history is unavailable, we simply skip rollback for that table
        history_timestamps[tbl] = None

# COMMAND ----------
# ------------------------------------------------------------
# Begin migration logic (simulate transaction with try/except)
# ------------------------------------------------------------
try:
    # ------------------------------------------------------------------
    # 1. Close off existing Dimension.Customer rows that are still open
    # ------------------------------------------------------------------
    # Compute the earliest valid_from per WWI Customer ID from the staging table
    spark.sql("""
        CREATE OR REPLACE TEMP VIEW RowsToCloseOff AS
        SELECT
            `WWI Customer ID` AS wwi_customer_id,
            MIN(`Valid From`) AS valid_from
        FROM Integration.Customer_Staging
        GROUP BY `WWI Customer ID`
    """)

    # Use MERGE to update the Valid To field where it matches END_OF_TIME
    spark.sql(f"""
        MERGE INTO Dimension.Customer AS target
        USING RowsToCloseOff AS source
        ON target.`WWI Customer ID` = source.wwi_customer_id
           AND target.`Valid To` = TIMESTAMP('{END_OF_TIME}')
        WHEN MATCHED THEN
            UPDATE SET target.`Valid To` = source.valid_from
    """)

    # ------------------------------------------------------------------
    # 2. Insert new rows into Dimension.Customer from the staging table
    # ------------------------------------------------------------------
    spark.sql(f"""
        INSERT INTO Dimension.Customer (
            `WWI Customer ID`,
            Customer,
            `Bill To Customer`,
            Category,
            `Buying Group`,
            `Primary Contact`,
            `Postal Code`,
            `Valid From`,
            `Valid To`,
            `Lineage Key`
        )
        SELECT
            `WWI Customer ID`,
            Customer,
            `Bill To Customer`,
            Category,
            `Buying Group`,
            `Primary Contact`,
            `Postal Code`,
            `Valid From`,
            `Valid To`,
            {lineage_key}  -- inject the lineage key we retrieved earlier
        FROM Integration.Customer_Staging
    """)

    # ------------------------------------------------------------------
    # 3. Mark the lineage entry as completed and successful
    # ------------------------------------------------------------------
    spark.sql(f"""
        UPDATE Integration.Lineage
        SET `Data Load Completed` = current_timestamp(),
            `Was Successful` = 1
        WHERE `Lineage Key` = {lineage_key}
    """)

    # ------------------------------------------------------------------
    # 4. Propagate the source system cutoff time to the ETL Cutoff table
    # ------------------------------------------------------------------
    # First, fetch the cutoff time for the current lineage key
    cutoff_df = spark.sql(f"""
        SELECT `Source System Cutoff Time` AS cutoff_time
        FROM Integration.Lineage
        WHERE `Lineage Key` = {lineage_key}
        LIMIT 1
    """)
    if cutoff_df.count() > 0:
        cutoff_time = cutoff_df.collect()[0]["cutoff_time"]
        # Update the ETL Cutoff table for the Customer entity
        spark.sql(f"""
            UPDATE Integration.`ETL Cutoff`
            SET `Cutoff Time` = TIMESTAMP('{cutoff_time}')
            WHERE `Table Name` = 'Customer'
        """)
    else:
        # If for some reason the cutoff time is missing, log a warning
        print(f"Warning: No cutoff time found for Lineage Key {lineage_key}")

    # ------------------------------------------------------------
    # If we reach this point, all operations succeeded – simulate COMMIT
    # ------------------------------------------------------------
    print("Customer data migration completed successfully.")

except Exception as e:
    # ------------------------------------------------------------
    # Rollback: restore each affected Delta table to its pre‑migration state
    # ------------------------------------------------------------
    print(f"Error during migration: {e}")
    for tbl, ts in history_timestamps.items():
        if ts is not None:
            try:
                spark.sql(f"RESTORE TABLE {tbl} TO TIMESTAMP AS OF '{ts}'")
                print(f"Restored {tbl} to timestamp {ts}")
            except Exception as restore_err:
                print(f"Failed to restore {tbl}: {restore_err}")
    # Re‑raise the exception to stop further execution
    raise

finally:
    # ------------------------------------------------------------
    # Cleanup temporary view used for the UPDATE logic
    # ------------------------------------------------------------
    spark.sql("DROP VIEW IF EXISTS RowsToCloseOff")