# Databricks notebook source
# COMMAND ----------
# Setup imports (Databricks provides a SparkSession by default)
import sys
from datetime import datetime

# COMMAND ----------
# --------------------------------------------------------------------
# Define constant representing an open-ended valid‑to date
# --------------------------------------------------------------------
end_of_time = "9999-12-31 23:59:59.9999999"

# COMMAND ----------
# --------------------------------------------------------------------
# Capture the latest version timestamps for tables that will be modified.
# These timestamps are used to restore the tables if any step fails.
# --------------------------------------------------------------------
history_ts = {}
tables_to_track = [
    "Dimension.City",
    "Integration.Lineage",
    "Integration.ETL_Cutoff",
    "Integration.City_Staging"
]

# COMMAND ----------
for tbl in tables_to_track:
    try:
        ts = (
            spark.sql(f"DESCRIBE HISTORY {tbl} LIMIT 1")
            .select("timestamp")
            .first()["timestamp"]
        )
        history_ts[tbl] = ts
    except Exception:
        # If history is unavailable (e.g., non‑Delta table), store None
        history_ts[tbl] = None

# COMMAND ----------
# --------------------------------------------------------------------
# Begin the migration logic.
# Exception handling simulates transaction semantics:
#   - If any step fails, the previously captured timestamps are used to
#     restore the affected Delta tables.
# --------------------------------------------------------------------
try:
    # ----------------------------------------------------------------
    # 1) Determine the current lineage key for the City load.
    #    Equivalent to:
    #    SELECT TOP(1) [Lineage Key] ... ORDER BY [Lineage Key] DESC
    # ----------------------------------------------------------------
    lineage_key_df = spark.sql("""
        SELECT `Lineage Key`
        FROM Integration.Lineage
        WHERE `Table Name` = 'City' AND `Data Load Completed` IS NULL
        ORDER BY `Lineage Key` DESC
        LIMIT 1
    """)
    lineage_row = lineage_key_df.first()
    if lineage_row is None:
        raise Exception("No pending lineage record found for the City table.")
    lineage_key = lineage_row["Lineage Key"]

    # ----------------------------------------------------------------
    # 2) Close off existing rows in the dimension by setting their
    #    Valid To to the earliest Valid From from the staging data.
    #    Implemented with MERGE because Databricks does not support
    #    UPDATE ... FROM syntax.
    # ----------------------------------------------------------------
    spark.sql(f"""
        MERGE INTO Dimension.City AS c
        USING (
            SELECT `WWI City ID`, MIN(`Valid From`) AS `Valid From`
            FROM Integration.City_Staging
            GROUP BY `WWI City ID`
        ) AS rtco
        ON c.`WWI City ID` = rtco.`WWI City ID`
           AND c.`Valid To` = TIMESTAMP('{end_of_time}')
        WHEN MATCHED THEN
            UPDATE SET c.`Valid To` = rtco.`Valid From`
    """)

    # ----------------------------------------------------------------
    # 3) Insert the new staged rows into the dimension table.
    #    The constant lineage key is injected directly into the SELECT.
    # ----------------------------------------------------------------
    spark.sql(f"""
        INSERT INTO Dimension.City
            (`WWI City ID`, City, `State Province`, Country, Continent, `Sales Territory`, Region, Subregion, Location,
             `Latest Recorded Population`, `Valid From`, `Valid To`, `Lineage Key`)
        SELECT
            `WWI City ID`,
            City,
            `State Province`,
            Country,
            Continent,
            `Sales Territory`,
            Region,
            Subregion,
            `Location`,
            `Latest Recorded Population`,
            `Valid From`,
            `Valid To`,
            {lineage_key} AS `Lineage Key`
        FROM Integration.City_Staging
    """)

    # ----------------------------------------------------------------
    # 4) Mark the lineage record as completed and successful.
    # ----------------------------------------------------------------
    spark.sql(f"""
        UPDATE Integration.Lineage
        SET `Data Load Completed` = current_timestamp(),
            `Was Successful` = 1
        WHERE `Lineage Key` = {lineage_key}
    """)

    # ----------------------------------------------------------------
    # 5) Propagate the source system cutoff time to the ETL Cutoff table.
    #    Because Spark SQL does not support UPDATE with a subquery in the
    #    SET clause, we first retrieve the value into a Python variable.
    # ----------------------------------------------------------------
    cutoff_row = (
        spark.sql(f"""
            SELECT `Source System Cutoff Time` AS ct
            FROM Integration.Lineage
            WHERE `Lineage Key` = {lineage_key}
            LIMIT 1
        """)
        .first()
    )
    if cutoff_row is not None:
        cutoff_time = cutoff_row["ct"]
        # Ensure the timestamp is formatted correctly for SQL
        cutoff_time_str = cutoff_time.strftime("%Y-%m-%d %H:%M:%S.%f") if isinstance(cutoff_time, datetime) else str(cutoff_time)
        spark.sql(f"""
            UPDATE Integration.ETL_Cutoff
            SET `Cutoff Time` = TIMESTAMP('{cutoff_time_str}')
            WHERE `Table Name` = 'City'
        """)
    else:
        # If no cutoff time is found, log a warning but continue.
        print("Warning: No source system cutoff time found for the current lineage key.")

except Exception as e:
    # ----------------------------------------------------------------
    # Roll back any changes by restoring each tracked table to its
    # previous version (if a timestamp was captured). This mimics the
    # ROLLBACK behavior of the original T‑SQL procedure.
    # ----------------------------------------------------------------
    for tbl, ts in history_ts.items():
        if ts is not None:
            try:
                spark.sql(f"RESTORE TABLE {tbl} TO TIMESTAMP AS OF '{ts}'")
                print(f"Restored table {tbl} to timestamp {ts}")
            except Exception as restore_err:
                print(f"Failed to restore table {tbl}: {restore_err}", file=sys.stderr)
    # Re‑raise the original exception to signal failure
    raise e

# COMMAND ----------
# --------------------------------------------------------------------
# If execution reaches this point, all steps succeeded.
# Optionally, display the freshly inserted rows for verification.
# --------------------------------------------------------------------
display(
    spark.sql("""
        SELECT *
        FROM Dimension.City
        WHERE `Lineage Key` = {}
        ORDER BY `Valid From` DESC
    """.format(lineage_key))
)