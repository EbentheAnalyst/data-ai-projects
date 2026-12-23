# Databricks notebook source
# COMMAND ----------
# Setup: import required modules (Databricks already provides Spark session)
import sys
from datetime import datetime

# COMMAND ----------
# Define constant representing an open-ended end date (same as SQL's '9999‑12‑31 23:59:59.9999999')
END_OF_TIME = "9999-12-31 23:59:59.9999999"

# COMMAND ----------
# ------------------------------------------------------------------
# Step 1: Determine the LineageKey to use for this load.
# This mimics: 
#   SELECT TOP(1) [Lineage Key] 
#   FROM Integration.Lineage 
#   WHERE [Table Name] = N'Payment Method' AND [Data Load Completed] IS NULL 
#   ORDER BY [Lineage Key] DESC
# ------------------------------------------------------------------
lineage_df = spark.sql("""
SELECT `Lineage Key`
FROM Integration.Lineage
WHERE `Table Name` = 'Payment Method' AND `Data Load Completed` IS NULL
ORDER BY `Lineage Key` DESC
LIMIT 1
""")
if lineage_df.isEmpty():
    print("No pending lineage record found for 'Payment Method'.")
    sys.exit(1)

# COMMAND ----------
lineage_key = lineage_df.collect()[0]["Lineage Key"]
print(f"Using LineageKey = {lineage_key}")

# COMMAND ----------
# ------------------------------------------------------------------
# Step 2: Capture timestamps for possible rollback.
# We'll record the latest version timestamp of each table that will be modified.
# In case of failure we can restore to these timestamps.
# ------------------------------------------------------------------
def get_last_timestamp(table_name: str) -> str | None:
    try:
        hist = spark.sql(f"DESCRIBE HISTORY `{table_name}` LIMIT 1").collect()[0]
        return hist["timestamp"]
    except Exception:
        return None

# COMMAND ----------
dim_payment_method_ts = get_last_timestamp("Dimension.`Payment Method`")
integration_payment_method_staging_ts = get_last_timestamp("Integration.PaymentMethod_Staging")
integration_lineage_ts = get_last_timestamp("Integration.Lineage")
integration_etl_cutoff_ts = get_last_timestamp("Integration.`ETL Cutoff`")

# COMMAND ----------
# ------------------------------------------------------------------
# Step 3: Perform the data migration inside a try/except block.
# ------------------------------------------------------------------
try:
    # ------------------------------------------------------------------
    # 3.1: Build the RowsToCloseOff data (equivalent to the CTE in the original proc).
    # ------------------------------------------------------------------
    spark.sql("""
    CREATE OR REPLACE TEMP VIEW RowsToCloseOff AS
    SELECT 
        `WWI Payment Method ID`,
        MIN(`Valid From`) AS `Valid From`
    FROM Integration.PaymentMethod_Staging
    GROUP BY `WWI Payment Method ID`
    """)

    # ------------------------------------------------------------------
    # 3.2: Update existing Dim.Payment Method rows that are currently open-ended.
    # Use MERGE because Delta Lake does not support UPDATE...FROM.
    # ------------------------------------------------------------------
    spark.sql(f"""
    MERGE INTO Dimension.`Payment Method` AS target
    USING RowsToCloseOff AS src
    ON target.`WWI Payment Method ID` = src.`WWI Payment Method ID`
    AND target.`Valid To` = TIMESTAMP('{END_OF_TIME}')
    WHEN MATCHED THEN UPDATE SET target.`Valid To` = src.`Valid From`
    """)

    # ------------------------------------------------------------------
    # 3.3: Insert the staged payment method records into the dimension table,
    #   attaching the retrieved LineageKey.
    # ------------------------------------------------------------------
    spark.sql(f"""
    INSERT INTO Dimension.`Payment Method` (
        `WWI Payment Method ID`,
        `Payment Method`,
        `Valid From`,
        `Valid To`,
        `Lineage Key`
    )
    SELECT 
        `WWI Payment Method ID`,
        `Payment Method`,
        `Valid From`,
        `Valid To`,
        {lineage_key}
    FROM Integration.PaymentMethod_Staging
    """)

    # ------------------------------------------------------------------
    # 3.4: Mark the lineage record as completed and successful.
    # ------------------------------------------------------------------
    spark.sql(f"""
    UPDATE Integration.Lineage
    SET 
        `Data Load Completed` = CURRENT_TIMESTAMP(),
        `Was Successful` = 1
    WHERE `Lineage Key` = {lineage_key}
    """)

    # ------------------------------------------------------------------
    # 3.5: Propagate the source system cutoff time to the ETL Cutoff table.
    # ------------------------------------------------------------------
    spark.sql(f"""
    UPDATE Integration.`ETL Cutoff`
    SET `Cutoff Time` = (
        SELECT `Source System Cutoff Time`
        FROM Integration.Lineage
        WHERE `Lineage Key` = {lineage_key}
    )
    WHERE `Table Name` = 'Payment Method'
    """)

except Exception as e:
    # ------------------------------------------------------------------
    # Rollback: restore each modified table to its pre‑operation version, if possible.
    # ------------------------------------------------------------------
    print(f"Error during migration: {e}", file=sys.stderr)

    if dim_payment_method_ts:
        spark.sql(f"RESTORE TABLE `Dimension`.`Payment Method` TO TIMESTAMP AS OF '{dim_payment_method_ts}'")
        print("Restored Dimension.Payment Method to previous version.")
    if integration_payment_method_staging_ts:
        spark.sql(f"RESTORE TABLE Integration.PaymentMethod_Staging TO TIMESTAMP AS OF '{integration_payment_method_staging_ts}'")
    if integration_lineage_ts:
        spark.sql(f"RESTORE TABLE Integration.Lineage TO TIMESTAMP AS OF '{integration_lineage_ts}'")
    if integration_etl_cutoff_ts:
        spark.sql(f"RESTORE TABLE Integration.`ETL Cutoff` TO TIMESTAMP AS OF '{integration_etl_cutoff_ts}'")

    # Re‑raise the exception to stop further execution.
    raise

finally:
    # Clean up the temporary view created for RowsToCloseOff.
    spark.sql("DROP VIEW IF EXISTS RowsToCloseOff")

# COMMAND ----------
# ------------------------------------------------------------------
# Step 4: Optionally return a status or result set.
# In the original T‑SQL procedure the return value was 0.
# Here we simply print a success message.
# ------------------------------------------------------------------
print("Payment method data migration completed successfully.")