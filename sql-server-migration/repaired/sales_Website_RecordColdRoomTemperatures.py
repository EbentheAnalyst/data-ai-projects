# Databricks notebook source
# COMMAND ----------
# Setup: import any required modules (Databricks already provides spark)
import sys

# COMMAND ----------
# -------------------------------------------------------------------------
# Define input parameters using Databricks widgets.
# The sensor readings are expected to be available as a Delta table.
# Users should provide the fully qualified table name (e.g., `db.Schema.SensorReadings`).
# -------------------------------------------------------------------------
dbutils.widgets.text("sensor_readings_table", "", "Fully qualified name of the sensor readings table")
sensor_readings_tbl = dbutils.widgets.get("sensor_readings_table").strip()

# COMMAND ----------
if not sensor_readings_tbl:
    print("Error: sensor_readings_table widget must be set.")
    dbutils.notebook.exit("Missing sensor readings table name.")

# COMMAND ----------
# -------------------------------------------------------------------------
# Capture the current version timestamp of the target Delta table for possible rollback.
# This mimics the BEGIN TRANSACTION / ROLLBACK behavior from T‑SQL.
# -------------------------------------------------------------------------
target_table = "Warehouse.ColdRoomTemperatures"

# COMMAND ----------
try:
    history_row = spark.sql(f"DESCRIBE HISTORY {target_table} LIMIT 1").collect()[0]
    restore_timestamp = history_row["timestamp"]
except Exception as e:
    # If the target table does not exist or has no history, rollback cannot be performed.
    restore_timestamp = None
    print(f"Warning: Unable to capture restore timestamp for {target_table}. Details: {e}")

# COMMAND ----------
# -------------------------------------------------------------------------
# Perform upsert (UPDATE if exists, INSERT if not) using MERGE.
# This replaces the row‑by‑row WHILE loop and IF @@ROWCOUNT logic.
# -------------------------------------------------------------------------
try:
    # Ensure the source (sensor readings) table exists.
    spark.sql(f"SELECT 1 FROM {sensor_readings_tbl} LIMIT 1")

    # SQL Server kept every replaced reading by itself. Here the program saves them in the archive table.
    spark.sql(f"""
    INSERT INTO {target_table}_Archive (ColdRoomTemperatureID, ColdRoomSensorNumber, RecordedWhen, Temperature, ValidFrom, ValidTo)
    SELECT ColdRoomTemperatureID, ColdRoomSensorNumber, RecordedWhen, Temperature, ValidFrom, current_timestamp()
    FROM {target_table} WHERE ColdRoomSensorNumber IN (SELECT ColdRoomSensorNumber FROM {sensor_readings_tbl})
    UNION ALL
    SELECT t.ColdRoomTemperatureID, r.ColdRoomSensorNumber, r.RecordedWhen, r.Temperature, current_timestamp(), current_timestamp()
    FROM {sensor_readings_tbl} AS r LEFT JOIN {target_table} AS t ON t.ColdRoomSensorNumber = r.ColdRoomSensorNumber
    QUALIFY ROW_NUMBER() OVER (PARTITION BY r.ColdRoomSensorNumber ORDER BY r.SensorDataListID DESC) > 1
    """)

    # MERGE statement to apply all sensor readings in a set‑based manner.
    spark.sql(f"""
    MERGE INTO {target_table} AS target
    USING (
        SELECT
            ColdRoomSensorNumber,
            RecordedWhen,
            Temperature
        FROM {sensor_readings_tbl}
        QUALIFY ROW_NUMBER() OVER (PARTITION BY ColdRoomSensorNumber ORDER BY SensorDataListID DESC) = 1
    ) AS source
    ON target.ColdRoomSensorNumber = source.ColdRoomSensorNumber
    WHEN MATCHED THEN
        UPDATE SET
            target.RecordedWhen = source.RecordedWhen,
            target.Temperature   = source.Temperature,
            target.ValidFrom     = current_timestamp()
    WHEN NOT MATCHED THEN
        INSERT (ColdRoomSensorNumber, RecordedWhen, Temperature, ValidFrom, ValidTo)
        VALUES (source.ColdRoomSensorNumber, source.RecordedWhen, source.Temperature, current_timestamp(), TIMESTAMP'9999-12-31 23:59:59.999999')
    """)

    # -------------------------------------------------------------------------
    # Optional: Return the rows that were just upserted for verification.
    # -------------------------------------------------------------------------
    result_df = spark.sql(f"""
    SELECT *
    FROM {target_table}
    WHERE ColdRoomSensorNumber IN (
        SELECT ColdRoomSensorNumber
        FROM {sensor_readings_tbl}
    )
    """)
    display(result_df)

except Exception as ex:
    # -------------------------------------------------------------------------
    # Cleanup / rollback handling.
    # If an exception occurred above, attempt to restore the target table
    # to its previous version using the captured timestamp.
    # -------------------------------------------------------------------------
    print(f"Error during MERGE operation: {ex}", file=sys.stderr)
    if restore_timestamp is not None:
        try:
            spark.sql(
                f"RESTORE TABLE {target_table} TO TIMESTAMP AS OF '{restore_timestamp}'"
            )
            print(
                f"Rollback successful: {target_table} restored to timestamp {restore_timestamp}."
            )
        except Exception as restore_err:
            print(f"Rollback failed: {restore_err}", file=sys.stderr)
    else:
        print(
            "No restore point available; manual intervention may be required.",
            file=sys.stderr,
        )
    # Propagate the error to stop notebook execution if desired.
    raise
