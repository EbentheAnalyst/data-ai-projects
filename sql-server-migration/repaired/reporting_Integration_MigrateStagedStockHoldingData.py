# Databricks notebook source
# COMMAND ----------
# Setup: import functions that may be useful for later transformations
import pyspark.sql.functions as F

# COMMAND ----------
# -------------------------------------------------------------------------
# Step 1: Determine the lineage key for the current load
# -------------------------------------------------------------------------
# This mimics the T‑SQL variable @LineageKey which selects the most recent
# pending lineage record for the "Stock Holding" table.
lineage_df = spark.sql("""
SELECT `Lineage Key`
FROM `Integration`.`Lineage`
WHERE `Table Name` = 'Stock Holding'
  AND `Data Load Completed` IS NULL
ORDER BY `Lineage Key` DESC
LIMIT 1
""")
lineage_key_row = lineage_df.collect()
if not lineage_key_row:
    raise Exception("No pending lineage record found for 'Stock Holding'.")
lineage_key = lineage_key_row[0][0]  # Python integer representing the lineage key

# COMMAND ----------
# -------------------------------------------------------------------------
# Step 2: Capture the most recent version timestamp of the fact table
# (used for rollback if something fails)
# -------------------------------------------------------------------------
try:
    fact_history = spark.sql("DESCRIBE HISTORY `Fact`.Stock_Holding LIMIT 1").collect()[0]
    others = {t: spark.sql(f"DESCRIBE HISTORY {t} LIMIT 1").first()["timestamp"]
              for t in ("Integration.StockHolding_Staging", "Integration.Lineage", "Integration.ETL_Cutoff")}
    fact_restore_timestamp = fact_history["timestamp"]
except Exception:
    # If history is unavailable, set to None (no rollback will be attempted)
    fact_restore_timestamp = None

# COMMAND ----------
# -------------------------------------------------------------------------
# Step 3: Perform the data migration inside a simulated transaction
# -------------------------------------------------------------------------
try:
    # ---------------------------------------------------------------------
    # Update the staging table so that each row has the correct Stock Item Key
    # ---------------------------------------------------------------------
    # In T‑SQL this is done with a scalar sub‑query and COALESCE.
    # In Spark we use MERGE to join the latest Stock Item record.
    spark.sql(f"""
    MERGE INTO `Integration`.`StockHolding_Staging` AS target
    USING (
        SELECT
            si.`WWI Stock Item ID`,
            si.`Stock Item Key`,
            row_number() OVER (PARTITION BY si.`WWI Stock Item ID` ORDER BY si.`Valid To` DESC) AS rn
        FROM `Dimension`.Stock_Item si
    ) AS source
    ON target.`WWI Stock Item ID` = source.`WWI Stock Item ID` AND source.rn = 1
    WHEN MATCHED THEN UPDATE SET
        target.`Stock Item Key` = COALESCE(source.`Stock Item Key`, 0)
    """)

    # ---------------------------------------------------------------------
    # Truncate the target fact table (Delta supports TRUNCATE)
    # ---------------------------------------------------------------------
    spark.sql("TRUNCATE TABLE `Fact`.Stock_Holding")

    # ---------------------------------------------------------------------
    # Insert the transformed data from staging into the fact table,
    # attaching the lineage key computed earlier.
    # ---------------------------------------------------------------------
    spark.sql(f"""
    INSERT INTO `Fact`.Stock_Holding (
        `Stock Item Key`,
        `Quantity On Hand`,
        `Bin Location`,
        `Last Stocktake Quantity`,
        `Last Cost Price`,
        `Reorder Level`,
        `Target Stock Level`,
        `Lineage Key`
    )
    SELECT
        `Stock Item Key`,
        `Quantity On Hand`,
        `Bin Location`,
        `Last Stocktake Quantity`,
        `Last Cost Price`,
        `Reorder Level`,
        `Target Stock Level`,
        {lineage_key} AS `Lineage Key`
    FROM `Integration`.`StockHolding_Staging`
    """)

    # ---------------------------------------------------------------------
    # Mark the lineage record as completed and successful
    # ---------------------------------------------------------------------
    spark.sql(f"""
    UPDATE `Integration`.`Lineage`
    SET
        `Data Load Completed` = current_timestamp(),
        `Was Successful` = 1
    WHERE `Lineage Key` = {lineage_key}
    """)

    # ---------------------------------------------------------------------
    # Propagate the source system cutoff time to the ETL Cutoff table
    # ---------------------------------------------------------------------
    spark.sql(f"""
    UPDATE `Integration`.ETL_Cutoff
    SET `Cutoff Time` = (
        SELECT `Source System Cutoff Time`
        FROM `Integration`.`Lineage`
        WHERE `Lineage Key` = {lineage_key}
    )
    WHERE `Table Name` = 'Stock Holding'
    """)

except Exception as e:
    # -----------------------------------------------------------------
    # Rollback: restore the fact table to its previous version if possible
    # -----------------------------------------------------------------
    if fact_restore_timestamp:
        try:
            for table, moment in others.items():
                spark.sql(f"RESTORE TABLE {table} TO TIMESTAMP AS OF '{moment}'")
            spark.sql(f"RESTORE TABLE `Fact`.Stock_Holding TO TIMESTAMP AS OF '{fact_restore_timestamp}'")
            print("Fact table restored to its previous version due to error.")
        except Exception as restore_err:
            print(f"Rollback failed: {restore_err}")
    # Reraise the original exception after attempting rollback
    raise e

# COMMAND ----------
# -------------------------------------------------------------------------
# Optional: Return a success indicator (in T‑SQL the procedure returns 0)
# In Databricks notebooks, we can simply end the script; the absence of an
# exception indicates success.
# -------------------------------------------------------------------------
print("Data migration completed successfully.")