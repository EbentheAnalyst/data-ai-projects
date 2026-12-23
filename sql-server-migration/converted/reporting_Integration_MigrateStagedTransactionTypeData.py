# Databricks notebook source
# COMMAND ----------
# --------------------------------------------------------------
# Setup: import modules (Databricks provides Spark session by default)
# --------------------------------------------------------------

from datetime import datetime

# COMMAND ----------
# --------------------------------------------------------------
# Define constants and initial variables
# --------------------------------------------------------------

# End of time sentinel value (equivalent to SQL datetime2 '9999‑12‑31 23:59:59.9999999')
END_OF_TIME = "9999-12-31 23:59:59.9999999"

# COMMAND ----------
# --------------------------------------------------------------
# Retrieve the current LineageKey for the “Transaction Type” load
# --------------------------------------------------------------

# This query mirrors:
# SELECT TOP(1) [Lineage Key] FROM Integration.Lineage
# WHERE [Table Name] = N'Transaction Type' AND [Data Load Completed] IS NULL
# ORDER BY [Lineage Key] DESC
lineage_key_df = spark.sql(f"""
SELECT `Lineage Key`
FROM Integration.Lineage
WHERE `Table Name` = 'Transaction Type' AND `Data Load Completed` IS NULL
ORDER BY `Lineage Key` DESC
LIMIT 1
""")
# COMMAND ----------
# Assume the result set contains at most one row
lineage_key_row = lineage_key_df.first()
if lineage_key_row is None:
    raise Exception("No pending lineage record found for 'Transaction Type'.")
LINEAGE_KEY = lineage_key_row["Lineage Key"]

# COMMAND ----------
# --------------------------------------------------------------
# Capture pre‑change timestamps for rollback (Delta table HISTORY)
# --------------------------------------------------------------

def get_latest_timestamp(table_name: str) -> str | None:
    """Return the timestamp of the most recent version of a Delta table."""
    try:
        hist = spark.sql(f"DESCRIBE HISTORY `{table_name}` LIMIT 1").collect()[0]
        return hist["timestamp"]
    except Exception:
        # Table may not have history (e.g., not a Delta table) – ignore rollback for it
        return None

# COMMAND ----------
# Store timestamps for tables that will be modified
ts_dim_tran_type = get_latest_timestamp("Dimension.`Transaction Type`")
ts_integration_lineage = get_latest_timestamp("Integration.Lineage")
ts_etl_cutoff = get_latest_timestamp("Integration.`ETL Cutoff`")

# COMMAND ----------
# --------------------------------------------------------------
# Perform the data‑migration logic inside a try/except block
# --------------------------------------------------------------

try:
    # ------------------------------------------------------------------
    # 1) Close off existing rows in Dimension.`Transaction Type`
    #    (update Valid To = earliest Valid From from staging)
    # ------------------------------------------------------------------

    # Build a temporary view representing the CTE RowsToCloseOff
    spark.sql("""
    CREATE OR REPLACE TEMP VIEW RowsToCloseOff AS
    SELECT
        pm.`WWI Transaction Type ID`,
        MIN(pm.`Valid From`) AS `Valid From`
    FROM Integration.TransactionType_Staging AS pm
    GROUP BY pm.`WWI Transaction Type ID`
    """)

    # Use MERGE to emulate the UPDATE with JOIN (Delta does not support FROM in UPDATE)
    spark.sql(f"""
    MERGE INTO Dimension.`Transaction Type` AS target
    USING RowsToCloseOff AS src
    ON target.`WWI Transaction Type ID` = src.`WWI Transaction Type ID`
    WHEN MATCHED AND target.`Valid To` = TIMESTAMP('{END_OF_TIME}') THEN
      UPDATE SET target.`Valid To` = src.`Valid From`
    """)

    # Clean up the temporary view
    spark.sql("DROP VIEW IF EXISTS RowsToCloseOff")

    # ------------------------------------------------------------------
    # 2) Insert new rows from the staging table into the dimension table
    # ------------------------------------------------------------------
    spark.sql(f"""
    INSERT INTO Dimension.`Transaction Type` (`WWI Transaction Type ID`,
                                                `Transaction Type`,
                                                `Valid From`,
                                                `Valid To`,
                                                `Lineage Key`)
    SELECT
        `WWI Transaction Type ID`,
        `Transaction Type`,
        `Valid From`,
        `Valid To`,
        {LINEAGE_KEY}
    FROM Integration.TransactionType_Staging
    """)

    # ------------------------------------------------------------------
    # 3) Mark the lineage record as completed and successful
    # ------------------------------------------------------------------
    spark.sql(f"""
    UPDATE Integration.Lineage
    SET `Data Load Completed` = current_timestamp(),
        `Was Successful` = 1
    WHERE `Lineage Key` = {LINEAGE_KEY}
    """)

    # ------------------------------------------------------------------
    # 4) Propagate the source system cutoff time to the ETL Cutoff table
    # ------------------------------------------------------------------
    # This mirrors a correlated UPDATE with a sub‑query.
    spark.sql(f"""
    MERGE INTO Integration.`ETL Cutoff` AS target
    USING (
        SELECT `Source System Cutoff Time` AS cutoff
        FROM Integration.Lineage
        WHERE `Lineage Key` = {LINEAGE_KEY}
    ) AS src
    ON target.`Table Name` = 'Transaction Type'
    WHEN MATCHED THEN UPDATE SET target.`Cutoff Time` = src.cutoff
    """)

    # --------------------------------------------------------------
    # If everything succeeded, optionally display a verification query
    # --------------------------------------------------------------
    result_df = spark.sql(f"""
    SELECT *
    FROM Dimension.`Transaction Type`
    WHERE `Lineage Key` = {LINEAGE_KEY}
    ORDER BY `Valid From` DESC
    """)
    display(result_df)

except Exception as e:
    # --------------------------------------------------------------
    # Roll back any modified Delta tables to their previous state
    # --------------------------------------------------------------
    # NOTE: RESTORE works only on Delta tables; if a table lacks history, it
    # will be left unchanged.
    if ts_dim_tran_type:
        spark.sql(f"RESTORE TABLE `Dimension`.`Transaction Type` TO TIMESTAMP AS OF '{ts_dim_tran_type}'")
    if ts_integration_lineage:
        spark.sql(f"RESTORE TABLE Integration.Lineage TO TIMESTAMP AS OF '{ts_integration_lineage}'")
    if ts_etl_cutoff:
        spark.sql(f"RESTORE TABLE Integration.`ETL Cutoff` TO TIMESTAMP AS OF '{ts_etl_cutoff}'")
    # Re‑raise the exception after attempting rollback
    raise e
