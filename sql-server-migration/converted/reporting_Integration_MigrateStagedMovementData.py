# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: import required modules (if any)
# ------------------------------------------------------------
from datetime import datetime

# COMMAND ----------
# ------------------------------------------------------------
# Helper function to safely retrieve a single value from a Spark SQL query
# ------------------------------------------------------------
def get_single_value(sql: str):
    """Execute a query that should return exactly one row and one column, and return that value."""
    df = spark.sql(sql)
    row = df.first()
    return row[0] if row else None

# COMMAND ----------
# ------------------------------------------------------------
# Begin simulated transaction
# ------------------------------------------------------------
try:
    # --------------------------------------------------------
    # Capture history timestamps for potential rollback
    # --------------------------------------------------------
    lineage_hist = spark.sql("DESCRIBE HISTORY Integration.Lineage LIMIT 1").collect()
    movement_hist = spark.sql("DESCRIBE HISTORY Integration.Movement_Staging LIMIT 1").collect()
    fact_hist = spark.sql("DESCRIBE HISTORY Fact.Movement LIMIT 1").collect()
    etl_cutoff_hist = spark.sql("DESCRIBE HISTORY Integration.`ETL Cutoff` LIMIT 1").collect()

    lineage_restore_ts = lineage_hist[0]["timestamp"] if lineage_hist else None
    movement_restore_ts = movement_hist[0]["timestamp"] if movement_hist else None
    fact_restore_ts = fact_hist[0]["timestamp"] if fact_hist else None
    etl_cutoff_restore_ts = etl_cutoff_hist[0]["timestamp"] if etl_cutoff_hist else None

    # --------------------------------------------------------
    # Step 1: Determine the LineageKey to use for this load
    # --------------------------------------------------------
    lineage_key_sql = """
        SELECT `Lineage Key`
        FROM Integration.Lineage
        WHERE `Table Name` = 'Movement' AND `Data Load Completed` IS NULL
        ORDER BY `Lineage Key` DESC
        LIMIT 1
    """
    lineage_key = get_single_value(lineage_key_sql)

    if lineage_key is None:
        raise ValueError("No pending lineage record found for table 'Movement'.")

    # --------------------------------------------------------
    # Step 2: Enrich the staging table with surrogate keys
    # --------------------------------------------------------
    spark.sql(f"""
        MERGE INTO Integration.Movement_Staging AS target
        USING (
            SELECT
                m.`WWI Stock Item Transaction ID`,
                COALESCE(si.`Stock Item Key`, 0) AS `Stock Item Key`,
                COALESCE(c.`Customer Key`, 0) AS `Customer Key`,
                COALESCE(s.`Supplier Key`, 0) AS `Supplier Key`,
                COALESCE(tt.`Transaction Type Key`, 0) AS `Transaction Type Key`
            FROM Integration.Movement_Staging AS m
            LEFT JOIN Dimension.`Stock Item` AS si
                ON si.`WWI Stock Item ID` = m.`WWI Stock Item ID`
                AND m.`Last Modified When` > si.`Valid From`
                AND m.`Last Modified When` <= si.`Valid To`
            LEFT JOIN Dimension.Customer AS c
                ON c.`WWI Customer ID` = m.`WWI Customer ID`
                AND m.`Last Modified When` > c.`Valid From`
                AND m.`Last Modified When` <= c.`Valid To`
            LEFT JOIN Dimension.Supplier AS s
                ON s.`WWI Supplier ID` = m.`WWI Supplier ID`
                AND m.`Last Modified When` > s.`Valid From`
                AND m.`Last Modified When` <= s.`Valid To`
            LEFT JOIN Dimension.`Transaction Type` AS tt
                ON tt.`WWI Transaction Type ID` = m.`WWI Transaction Type ID`
                AND m.`Last Modified When` > tt.`Valid From`
                AND m.`Last Modified When` <= tt.`Valid To`
        ) AS src
        ON target.`WWI Stock Item Transaction ID` = src.`WWI Stock Item Transaction ID`
        WHEN MATCHED THEN UPDATE SET
            target.`Stock Item Key` = src.`Stock Item Key`,
            target.`Customer Key`   = src.`Customer Key`,
            target.`Supplier Key`   = src.`Supplier Key`,
            target.`Transaction Type Key` = src.`Transaction Type Key`
    """)

    # --------------------------------------------------------
    # Step 3: Merge enriched staging data into the Fact table
    # --------------------------------------------------------
    spark.sql(f"""
        MERGE INTO Fact.Movement AS target
        USING Integration.Movement_Staging AS src
        ON target.`WWI Stock Item Transaction ID` = src.`WWI Stock Item Transaction ID`
        WHEN MATCHED THEN UPDATE SET
            target.`Date Key`            = src.`Date Key`,
            target.`Stock Item Key`      = src.`Stock Item Key`,
            target.`Customer Key`        = src.`Customer Key`,
            target.`Supplier Key`        = src.`Supplier Key`,
            target.`Transaction Type Key`= src.`Transaction Type Key`,
            target.`WWI Invoice ID`      = src.`WWI Invoice ID`,
            target.`WWI Purchase Order ID` = src.`WWI Purchase Order ID`,
            target.Quantity              = src.Quantity,
            target.`Lineage Key`         = {lineage_key}
        WHEN NOT MATCHED THEN INSERT (
            `Date Key`,
            `Stock Item Key`,
            `Customer Key`,
            `Supplier Key`,
            `Transaction Type Key`,
            `WWI Stock Item Transaction ID`,
            `WWI Invoice ID`,
            `WWI Purchase Order ID`,
            Quantity,
            `Lineage Key`
        ) VALUES (
            src.`Date Key`,
            src.`Stock Item Key`,
            src.`Customer Key`,
            src.`Supplier Key`,
            src.`Transaction Type Key`,
            src.`WWI Stock Item Transaction ID`,
            src.`WWI Invoice ID`,
            src.`WWI Purchase Order ID`,
            src.Quantity,
            {lineage_key}
        )
    """)

    # --------------------------------------------------------
    # Step 4: Mark the lineage record as completed successfully
    # --------------------------------------------------------
    spark.sql(f"""
        UPDATE Integration.Lineage
        SET `Data Load Completed` = current_timestamp(),
            `Was Successful` = 1
        WHERE `Lineage Key` = {lineage_key}
    """)

    # --------------------------------------------------------
    # Step 5: Propagate the source system cutoff time to the ETL Cutoff table
    # --------------------------------------------------------
    cutoff_time_sql = f"""
        SELECT `Source System Cutoff Time`
        FROM Integration.Lineage
        WHERE `Lineage Key` = {lineage_key}
        LIMIT 1
    """
    cutoff_time = get_single_value(cutoff_time_sql)

    if cutoff_time is not None:
        # Use the timestamp literal directly; Databricks parses the string as TIMESTAMP
        spark.sql(f"""
            UPDATE Integration.`ETL Cutoff`
            SET `Cutoff Time` = TIMESTAMP('{cutoff_time}')
            WHERE `Table Name` = 'Movement'
        """)
    else:
        print(f"Warning: No Source System Cutoff Time found for Lineage Key {lineage_key}")

    # --------------------------------------------------------
    # Transaction succeeded
    # --------------------------------------------------------
    print(f"Data migration for Lineage Key {lineage_key} completed successfully.")

except Exception as e:
    # --------------------------------------------------------
    # Error handling: restore tables to prior versions if possible
    # --------------------------------------------------------
    print(f"Error during migration: {e}")
    if lineage_restore_ts:
        spark.sql(f"RESTORE TABLE Integration.Lineage TO TIMESTAMP AS OF '{lineage_restore_ts}'")
        print("Restored Integration.Lineage to previous version.")
    if movement_restore_ts:
        spark.sql(f"RESTORE TABLE Integration.Movement_Staging TO TIMESTAMP AS OF '{movement_restore_ts}'")
        print("Restored Integration.Movement_Staging to previous version.")
    if fact_restore_ts:
        spark.sql(f"RESTORE TABLE Fact.Movement TO TIMESTAMP AS OF '{fact_restore_ts}'")
        print("Restored Fact.Movement to previous version.")
    if etl_cutoff_restore_ts:
        spark.sql(f"RESTORE TABLE Integration.`ETL Cutoff` TO TIMESTAMP AS OF '{etl_cutoff_restore_ts}'")
        print("Restored Integration.ETL Cutoff to previous version.")
    raise

# COMMAND ----------
# ------------------------------------------------------------
# Optional verification: display a few rows from the fact table
# ------------------------------------------------------------
display(
    spark.sql(
        f"SELECT * FROM Fact.Movement WHERE `Lineage Key` = {lineage_key} LIMIT 5"
    )
)
