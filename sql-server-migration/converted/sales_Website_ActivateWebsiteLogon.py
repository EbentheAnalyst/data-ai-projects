# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: import required libraries and define input widgets
# ------------------------------------------------------------
# Databricks provides the Spark session as `spark`; we only need
# standard Python imports and Databricks widget utilities.

import sys

# COMMAND ----------
# Define widgets for procedure parameters
dbutils.widgets.text("PersonID", "", "Person ID (int)")
dbutils.widgets.text("LogonName", "", "Logon name (varchar)")
dbutils.widgets.text("InitialPassword", "", "Initial password (varchar)")

# COMMAND ----------
# ------------------------------------------------------------
# Retrieve and validate input parameters
# ------------------------------------------------------------
try:
    person_id = int(dbutils.widgets.get("PersonID"))
    logon_name = dbutils.widgets.get("LogonName")
    initial_password = dbutils.widgets.get("InitialPassword")
except Exception as e:
    print(f"Parameter conversion error: {e}")
    dbutils.notebook.exit("Invalid input parameters")

# COMMAND ----------
# ------------------------------------------------------------
# Capture the current version of the People table for possible rollback
# ------------------------------------------------------------
# Databricks Delta keeps a history of table versions. We store the latest
# timestamp so we can restore the table if the update fails.
try:
    hist_row = spark.sql("DESCRIBE HISTORY `Application`.People LIMIT 1").collect()[0]
    restore_timestamp = hist_row["timestamp"]
except Exception as e:
    # If history is unavailable we proceed without a rollback point.
    print(f"Unable to retrieve table history: {e}")
    restore_timestamp = None

# COMMAND ----------
# ------------------------------------------------------------
# Perform the update inside a try‑except block to simulate a transaction
# ------------------------------------------------------------
try:
    # Update statement:
    # - Enable logon for the specified person (excluding PersonID = 1)
    # - Set the logon name
    # - Compute SHA2_256 hash of InitialPassword concatenated with FullName
    # - Copy UserPreferences from the Person with PersonID = 1
    spark.sql(f"""
        UPDATE `Application`.People
        SET
            IsPermittedToLogon = 1,
            LogonName = '{logon_name}',
            HashedPassword = sha2(concat('{initial_password}', FullName), 256),
            UserPreferences = (SELECT UserPreferences FROM `Application`.People WHERE PersonID = 1)
        WHERE
            PersonID = {person_id}
            AND PersonID <> 1
            AND IsPermittedToLogon = 0
    """)

    # Verify that a row was actually updated.
    # If no rows match the criteria, the update had no effect.
    rows_updated = spark.sql(f"""
        SELECT COUNT(*) AS cnt
        FROM `Application`.People
        WHERE PersonID = {person_id}
          AND IsPermittedToLogon = 1
    """).collect()[0]["cnt"]

    if rows_updated == 0:
        # Simulate the THROW behavior from T‑SQL.
        raise ValueError("Invalid PersonID: must be non‑1, exist, and not already enabled")

except Exception as err:
    # --------------------------------------------------------
    # Rollback using Delta RESTORE if a timestamp was captured
    # --------------------------------------------------------
    if restore_timestamp is not None:
        try:
            spark.sql(f"RESTORE TABLE `Application`.People TO TIMESTAMP AS OF '{restore_timestamp}'")
            print("Rollback successful: People table restored to previous state.")
        except Exception as restore_err:
            print(f"Rollback failed: {restore_err}")
    else:
        print("No restore point available; cannot roll back changes.")

    # Propagate the error after attempting rollback
    print(f"Error during update: {err}")
    dbutils.notebook.exit(str(err))

# COMMAND ----------
# ------------------------------------------------------------
# Return the updated row (equivalent to the final SELECT in the procedure)
# ------------------------------------------------------------
updated_df = spark.sql(f"SELECT * FROM `Application`.People WHERE PersonID = {person_id}")
display(updated_df)