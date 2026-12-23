# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: import required modules (Databricks provides Spark session)
# ------------------------------------------------------------
from datetime import datetime
from typing import Optional  # Added for compatibility with older Python versions

# COMMAND ----------
# ------------------------------------------------------------
# Define constant for "end of time" (used to mark open‑ended rows)
# ------------------------------------------------------------
END_OF_TIME = "9999-12-31 23:59:59.9999999"

# COMMAND ----------
# ------------------------------------------------------------
# Helper: capture the latest version timestamp for a Delta table
# ------------------------------------------------------------
def get_latest_timestamp(table_name: str) -> Optional[str]:
    """
    Returns the timestamp of the most recent commit for the given Delta table.
    If the table has no history, returns None.
    """
    try:
        hist_row = spark.sql(f"DESCRIBE HISTORY {table_name} LIMIT 1").collect()[0]
        return hist_row["timestamp"]
    except Exception:
        return None

# COMMAND ----------
# ------------------------------------------------------------
# Begin simulated transaction
# ------------------------------------------------------------
# Capture pre‑change timestamps for tables that will be modified
employee_ts = get_latest_timestamp("Dimension.Employee")
lineage_ts = get_latest_timestamp("Integration.Lineage")
etl_cutoff_ts = get_latest_timestamp("Integration.`ETL Cutoff`")

# COMMAND ----------
try:
    # --------------------------------------------------------
    # 1. Determine the LineageKey to associate with this load
    # --------------------------------------------------------
    lineage_key_df = spark.sql("""
        SELECT `Lineage Key` FROM Integration.Lineage
        WHERE `Table Name` = 'Employee' AND `Data Load Completed` IS NULL
        ORDER BY `Lineage Key` DESC
        LIMIT 1
    """)
    # If no pending lineage row is found, abort
    if lineage_key_df.count() == 0:
        raise ValueError("No pending lineage entry found for Employee.")
    lineage_key = lineage_key_df.first()["Lineage Key"]

    # --------------------------------------------------------
    # 2. Build the RowsToCloseOff view (minimum Valid From per WWI Employee ID)
    # --------------------------------------------------------
    spark.sql("""
        CREATE OR REPLACE TEMP VIEW RowsToCloseOff AS
        SELECT
            `WWI Employee ID`,
            MIN(`Valid From`) AS `Valid From`
        FROM Integration.Employee_Staging
        GROUP BY `WWI Employee ID`
    """)

    # --------------------------------------------------------
    # 3. Close off existing open rows in the Dimension.Employee table
    #    (set Valid To = the earliest Valid From from staging)
    # --------------------------------------------------------
    spark.sql(f"""
        MERGE INTO Dimension.Employee AS target
        USING RowsToCloseOff AS source
        ON target.`WWI Employee ID` = source.`WWI Employee ID`
           AND target.`Valid To` = '{END_OF_TIME}'
        WHEN MATCHED THEN
          UPDATE SET target.`Valid To` = source.`Valid From`
    """)

    # --------------------------------------------------------
    # 4. Insert the new staged rows into Dimension.Employee,
    #    attaching the current LineageKey
    # --------------------------------------------------------
    spark.sql(f"""
        INSERT INTO Dimension.Employee
        (
            `WWI Employee ID`,
            Employee,
            `Preferred Name`,
            `Is Salesperson`,
            Photo,
            `Valid From`,
            `Valid To`,
            `Lineage Key`
        )
        SELECT
            `WWI Employee ID`,
            Employee,
            `Preferred Name`,
            `Is Salesperson`,
            Photo,
            `Valid From`,
            `Valid To`,
            {lineage_key} AS `Lineage Key`
        FROM Integration.Employee_Staging
    """)

    # --------------------------------------------------------
    # 5. Mark the lineage entry as completed and successful
    # --------------------------------------------------------
    spark.sql(f"""
        UPDATE Integration.Lineage
        SET `Data Load Completed` = current_timestamp(),
            `Was Successful` = 1
        WHERE `Lineage Key` = {lineage_key}
    """)

    # --------------------------------------------------------
    # 6. Propagate the source system cutoff time to the ETL Cutoff table
    # --------------------------------------------------------
    spark.sql(f"""
        UPDATE Integration.`ETL Cutoff`
        SET `Cutoff Time` = (
            SELECT `Source System Cutoff Time`
            FROM Integration.Lineage
            WHERE `Lineage Key` = {lineage_key}
            LIMIT 1
          )
        WHERE `Table Name` = 'Employee'
    """)

    # --------------------------------------------------------
    # Transaction completed successfully – no explicit COMMIT needed
    # --------------------------------------------------------
except Exception as e:
    # --------------------------------------------------------
    # Rollback: restore each modified Delta table to its pre‑change state
    # --------------------------------------------------------
    if employee_ts is not None:
        spark.sql(f"RESTORE TABLE Dimension.Employee TO TIMESTAMP AS OF '{employee_ts}'")
    if lineage_ts is not None:
        spark.sql(f"RESTORE TABLE Integration.Lineage TO TIMESTAMP AS OF '{lineage_ts}'")
    if etl_cutoff_ts is not None:
        spark.sql(f"RESTORE TABLE Integration.`ETL Cutoff` TO TIMESTAMP AS OF '{etl_cutoff_ts}'")
    # Re‑raise the exception after rollback so the notebook fails visibly
    raise e
finally:
    # Clean up temporary view
    spark.sql("DROP VIEW IF EXISTS RowsToCloseOff")
