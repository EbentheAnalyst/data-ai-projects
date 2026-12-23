# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Migration of staged purchase data – Databricks Python conversion
# ------------------------------------------------------------
# This script reproduces the logic of the T‑SQL stored procedure
# `Integration.MigrateStagedPurchaseData`.  It uses Spark SQL
# (`spark.sql`) to perform the data‑manipulation steps, captures
# history timestamps for rollback, and handles errors with a
# try‑except‑finally pattern.

# ------------------------------------------------------------
# Imports (Databricks already provides a SparkSession)
# ------------------------------------------------------------
from pyspark.sql import functions as F

# COMMAND ----------
# ------------------------------------------------------------
# Helper: capture the latest version timestamp of a Delta table
# ------------------------------------------------------------
def get_latest_timestamp(table_name: str) -> str | None:
    """
    Returns the timestamp of the most recent commit for the given
    Delta table, or None if the table has no history.
    """
    try:
        # DESCRIBE HISTORY returns rows with a `timestamp` column
        ts_row = spark.sql(f"DESCRIBE HISTORY `{table_name}` LIMIT 1").collect()[0]
        return ts_row["timestamp"]
    except Exception:
        return None

# COMMAND ----------
# ------------------------------------------------------------
# 1. Determine the LineageKey to use for this load
# ------------------------------------------------------------
# Equivalent of:
#   SELECT TOP(1) [Lineage Key] FROM Integration.Lineage
#   WHERE [Table Name] = N'Purchase' AND [Data Load Completed] IS NULL
#   ORDER BY [Lineage Key] DESC
lineage_df = spark.sql("""
SELECT `Lineage Key`
FROM Integration.Lineage
WHERE `Table Name` = 'Purchase' AND `Data Load Completed` IS NULL
ORDER BY `Lineage Key` DESC
LIMIT 1
""")
# COMMAND ----------
# If no pending lineage row is found, abort the process
if lineage_df.rdd.isEmpty():
    raise RuntimeError("No pending lineage entry found for table 'Purchase'.")

# COMMAND ----------
lineage_key = lineage_df.collect()[0]["Lineage Key"]

# COMMAND ----------
# ------------------------------------------------------------
# 2. Capture history timestamps for tables that will be modified
#    (used for rollback if something fails)
# ------------------------------------------------------------
tables_to_track = [
    "Integration.Purchase_Staging",
    "Fact.Purchase",
    "Integration.Lineage",
    "Integration.ETL Cutoff"
]
history_ts = {tbl: get_latest_timestamp(tbl) for tbl in tables_to_track}

# COMMAND ----------
# ------------------------------------------------------------
# 3. Core migration logic wrapped in try/except for error handling
# ------------------------------------------------------------
try:
    # ------------------------------------------------------------------
    # 3.A Enrich Purchase_Staging with Supplier Key and Stock Item Key
    # ------------------------------------------------------------------
    # The original T‑SQL used scalar sub‑queries with COALESCE.
    # In Spark we achieve the same result with a MERGE that joins to the
    # dimension tables and picks the latest matching row (ordered by
    # Valid From).  If no match is found the COALESCE supplies 0.
    # ------------------------------------------------------------------
    spark.sql(f"""
    MERGE INTO Integration.Purchase_Staging AS target
    USING (
      SELECT
        p.`WWI Purchase Order ID`,
        COALESCE(s.`Supplier Key`, 0)   AS new_supplier_key,
        COALESCE(si.`Stock Item Key`, 0) AS new_stock_item_key
      FROM Integration.Purchase_Staging p
      LEFT JOIN Dimension.Supplier s
        ON s.`WWI Supplier ID` = p.`WWI Supplier ID`
       AND p.`Last Modified When` > s.`Valid From`
       AND p.`Last Modified When` <= s.`Valid To`
      LEFT JOIN Dimension.`Stock Item` si
        ON si.`WWI Stock Item ID` = p.`WWI Stock Item ID`
       AND p.`Last Modified When` > si.`Valid From`
       AND p.`Last Modified When` <= si.`Valid To`
    ) AS src
    ON target.`WWI Purchase Order ID` = src.`WWI Purchase Order ID`
    WHEN MATCHED THEN UPDATE SET
      target.`Supplier Key`   = src.new_supplier_key,
      target.`Stock Item Key` = src.new_stock_item_key
    """)

    # ------------------------------------------------------------------
    # 3.B Delete already‑loaded purchase rows from the fact table
    # ------------------------------------------------------------------
    # Databricks does not support a DELETE … FROM … JOIN syntax.
    # We therefore use a sub‑query that returns the IDs to delete.
    # ------------------------------------------------------------------
    spark.sql("""
    DELETE FROM Fact.Purchase
    WHERE `WWI Purchase Order ID` IN (
      SELECT `WWI Purchase Order ID`
      FROM Integration.Purchase_Staging
    )
    """)

    # ------------------------------------------------------------------
    # 3.C Insert the staged rows into the Fact.Purchase table,
    #     adding the computed LineageKey as a constant column.
    # ------------------------------------------------------------------
    spark.sql(f"""
    INSERT INTO Fact.Purchase (
      `Date Key`, `Supplier Key`, `Stock Item Key`,
      `WWI Purchase Order ID`, `Ordered Outers`, `Ordered Quantity`,
      `Received Outers`, Package, `Is Order Finalized`, `Lineage Key`
    )
    SELECT
      `Date Key`, `Supplier Key`, `Stock Item Key`,
      `WWI Purchase Order ID`, `Ordered Outers`, `Ordered Quantity`,
      `Received Outers`, Package, `Is Order Finalized`,
      {lineage_key} AS `Lineage Key`
    FROM Integration.Purchase_Staging
    """)

    # ------------------------------------------------------------------
    # 3.D Mark the lineage entry as completed and successful
    # ------------------------------------------------------------------
    spark.sql(f"""
    UPDATE Integration.Lineage
    SET `Data Load Completed` = current_timestamp(),
        `Was Successful`      = 1
    WHERE `Lineage Key` = {lineage_key}
    """)

    # ------------------------------------------------------------------
    # 3.E Update the ETL cutoff time based on the lineage row
    # ------------------------------------------------------------------
    # Spark does not allow an UPDATE with a scalar sub‑query directly.
    # We materialize the cutoff value into a temporary view and then
    # use it in the UPDATE.
    # ------------------------------------------------------------------
    spark.sql(f"""
    CREATE OR REPLACE TEMP VIEW cutoff_tmp AS
    SELECT `Source System Cutoff Time` AS cutoff_time
    FROM Integration.Lineage
    WHERE `Lineage Key` = {lineage_key}
    """)
    spark.sql("""
    UPDATE Integration.`ETL Cutoff`
    SET `Cutoff Time` = (SELECT cutoff_time FROM cutoff_tmp)
    WHERE `Table Name` = 'Purchase'
    """)
    # Clean up the temporary view
    spark.sql("DROP VIEW IF EXISTS cutoff_tmp")

    # ------------------------------------------------------------
    # If we reach this point all steps succeeded.
    # ------------------------------------------------------------
    print(f"Migration completed successfully. LineageKey = {lineage_key}")

except Exception as e:
    # ------------------------------------------------------------
    # 4. Rollback: restore each modified Delta table to its
    #    previous version (if a timestamp was captured).
    # ------------------------------------------------------------
    for tbl, ts in history_ts.items():
        if ts is not None:
            try:
                spark.sql(f"RESTORE TABLE `{tbl}` TO TIMESTAMP AS OF '{ts}'")
                print(f"Restored {tbl} to timestamp {ts}")
            except Exception as restore_err:
                print(f"Failed to restore {tbl}: {restore_err}")
        else:
            print(f"No history timestamp available for {tbl}; cannot auto‑restore.")
    # Re‑raise the original exception after attempting rollback
    raise e
