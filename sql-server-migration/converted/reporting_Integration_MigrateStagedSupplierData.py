# Databricks notebook source
# COMMAND ----------
# Setup: import required modules (Databricks provides Spark session by default)
from pyspark.sql import functions as F

# COMMAND ----------
# Define constant representing an open-ended future date
END_OF_TIME = "9999-12-31 23:59:59.9999999"

# COMMAND ----------
# -------------------------------------------------------------------------
# Retrieve the LineageKey for the most recent incomplete Supplier load
# -------------------------------------------------------------------------
lineage_key_df = spark.sql("""
SELECT `Lineage Key` 
FROM Integration.Lineage 
WHERE `Table Name` = 'Supplier' 
  AND `Data Load Completed` IS NULL 
ORDER BY `Lineage Key` DESC 
LIMIT 1
""")
lineage_key_row = lineage_key_df.first()
if lineage_key_row is None:
    raise Exception("No pending lineage entry found for Supplier.")
lineage_key = lineage_key_row["Lineage Key"]

# COMMAND ----------
# -------------------------------------------------------------------------
# Capture the current version timestamps for tables that will be modified.
# These timestamps are used for rollback in case of failure.
# -------------------------------------------------------------------------
def get_latest_timestamp(table_name: str):
    """Return the timestamp of the most recent commit for a Delta table."""
    hist = spark.sql(f"DESCRIBE HISTORY {table_name} LIMIT 1").collect()
    return hist[0]["timestamp"] if hist else None

# COMMAND ----------
# Tables to monitor for potential rollback
tables_to_monitor = [
    "Dimension.Supplier",
    "Integration.Supplier_Staging",  # staging is read‑only but included for safety
    "Integration.Lineage",
    "Integration.`ETL Cutoff`"
]

# COMMAND ----------
restore_timestamps = {tbl: get_latest_timestamp(tbl) for tbl in tables_to_monitor}

# COMMAND ----------
# -------------------------------------------------------------------------
# Begin the logical "transaction"
# -------------------------------------------------------------------------
try:
    # --------------------------------------------------------------
    # 1) Determine rows that need their Valid To closed off
    # --------------------------------------------------------------
    spark.sql("""
    CREATE OR REPLACE TEMP VIEW RowsToCloseOff AS
    SELECT 
        `WWI Supplier ID`,
        MIN(`Valid From`) AS `Valid From`
    FROM Integration.Supplier_Staging
    GROUP BY `WWI Supplier ID`
    """)

    # --------------------------------------------------------------
    # 2) Update existing Dimensional Supplier records to set Valid To
    #    using MERGE (Delta Lake does not support UPDATE … FROM)
    # --------------------------------------------------------------
    spark.sql(f"""
    MERGE INTO `Dimension`.`Supplier` AS target
    USING RowsToCloseOff AS src
    ON target.`WWI Supplier ID` = src.`WWI Supplier ID`
       AND target.`Valid To` = TIMESTAMP('{END_OF_TIME}')
    WHEN MATCHED THEN UPDATE SET
      target.`Valid To` = src.`Valid From`
    """)

    # --------------------------------------------------------------
    # 3) Insert new Supplier rows from the staging table
    # --------------------------------------------------------------
    spark.sql(f"""
    INSERT INTO `Dimension`.`Supplier` (
        `WWI Supplier ID`,
        Supplier,
        Category,
        `Primary Contact`,
        `Supplier Reference`,
        `Payment Days`,
        `Postal Code`,
        `Valid From`,
        `Valid To`,
        `Lineage Key`
    )
    SELECT
        `WWI Supplier ID`,
        Supplier,
        Category,
        `Primary Contact`,
        `Supplier Reference`,
        `Payment Days`,
        `Postal Code`,
        `Valid From`,
        `Valid To`,
        {lineage_key} AS `Lineage Key`
    FROM Integration.Supplier_Staging
    """)

    # --------------------------------------------------------------
    # 4) Mark the lineage entry as completed and successful
    # --------------------------------------------------------------
    spark.sql(f"""
    UPDATE Integration.Lineage
    SET `Data Load Completed` = CURRENT_TIMESTAMP(),
        `Was Successful` = 1
    WHERE `Lineage Key` = {lineage_key}
    """)

    # --------------------------------------------------------------
    # 5) Propagate the source system cutoff time to the ETL Cutoff table
    # --------------------------------------------------------------
    spark.sql(f"""
    UPDATE Integration.`ETL Cutoff`
    SET `Cutoff Time` = (
        SELECT `Source System Cutoff Time`
        FROM Integration.Lineage
        WHERE `Lineage Key` = {lineage_key}
    )
    WHERE `Table Name` = 'Supplier'
    """)

except Exception as e:
    # -----------------------------------------------------------------
    # Rollback: restore each monitored table to its version prior to the
    # attempted changes, if a prior timestamp is available.
    # -----------------------------------------------------------------
    for tbl, ts in restore_timestamps.items():
        if ts is not None:
            try:
                spark.sql(f"RESTORE TABLE {tbl} TO TIMESTAMP AS OF '{ts}'")
                print(f"Restored {tbl} to timestamp {ts}")
            except Exception as restore_err:
                print(f"Failed to restore {tbl}: {restore_err}")
    # Re‑raise the original exception after attempting rollback
    raise e

finally:
    # Clean up the temporary view used for the update logic
    spark.sql("DROP VIEW IF EXISTS RowsToCloseOff")

# COMMAND ----------
# -------------------------------------------------------------------------
# Optional: display the newly loaded Supplier rows for verification
# -------------------------------------------------------------------------
result_df = spark.sql(f"""
SELECT *
FROM `Dimension`.`Supplier`
WHERE `Lineage Key` = {lineage_key}
""")
display(result_df)