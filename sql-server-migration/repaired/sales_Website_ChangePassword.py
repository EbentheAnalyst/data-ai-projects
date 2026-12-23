# Databricks notebook source
# COMMAND ----------
# Setup: import any required modules (none needed for basic Spark SQL operations)
# Databricks provides the SparkSession as `spark` by default.

# -------------------------------------------------------------------------
# Create widgets for input parameters required by the stored procedure
# -------------------------------------------------------------------------
dbutils.widgets.text("PersonID", "", "Person ID (int)")
dbutils.widgets.text("OldPassword", "", "Old password (string)")
dbutils.widgets.text("NewPassword", "", "New password (string)")

# COMMAND ----------
# -------------------------------------------------------------------------
# Retrieve and cast widget values to appropriate Python types
# -------------------------------------------------------------------------
try:
    person_id = int(dbutils.widgets.get("PersonID"))
    old_password = dbutils.widgets.get("OldPassword")
    new_password = dbutils.widgets.get("NewPassword")
except Exception as e:
    print(f"Error parsing input parameters: {e}")
    dbutils.notebook.exit("Invalid input parameters")

# COMMAND ----------
# -------------------------------------------------------------------------
# Capture the latest version timestamp of the target Delta table for rollback
# -------------------------------------------------------------------------
restore_timestamp = None
try:
    history_row = spark.sql("DESCRIBE HISTORY `Application`.People LIMIT 1").collect()[0]
    restore_timestamp = history_row["timestamp"]
except Exception as e:
    # If history cannot be retrieved, we will not be able to roll back automatically
    print(f"Warning: Could not retrieve table history for rollback: {e}")

# COMMAND ----------
# -------------------------------------------------------------------------
# Validate that the person exists, is not the special ID 1, and that the old password matches
# -------------------------------------------------------------------------
validation_query = f"""
SELECT COUNT(*) AS cnt
FROM `Application`.People
WHERE PersonID = {person_id}
  AND PersonID <> 1
  AND HashedPassword = unhex(sha2(encode(concat('{old_password}', FullName), 'UTF-16LE'), 256))
"""
validation_df = spark.sql(validation_query)
valid_count = validation_df.collect()[0]["cnt"]

# COMMAND ----------
if valid_count == 0:
    # Emulate the PRINT statements from T‑SQL
    print("The PersonID must be valid, and the old password must be valid.")
    print("If the user has also changed name, please contact the IT staff to assist.")
    # Raise an exception similar to THROW in T‑SQL
    raise RuntimeError("Invalid Password Change")

# COMMAND ----------
# -------------------------------------------------------------------------
# Perform the password update inside a try/except block to enable rollback if needed
# -------------------------------------------------------------------------
try:
    update_sql = f"""
    UPDATE `Application`.People
    SET IsPermittedToLogon = 1,
        HashedPassword = unhex(sha2(encode(concat('{new_password}', FullName), 'UTF-16LE'), 256))
    WHERE PersonID = {person_id}
      AND PersonID <> 1
    """
    spark.sql(update_sql)

    # Retrieve and display the updated record
    result_df = spark.sql(f"SELECT * FROM `Application`.People WHERE PersonID = {person_id}")
    display(result_df)

except Exception as e:
    # If an error occurs, attempt to restore the table to its previous state
    if restore_timestamp is not None:
        try:
            spark.sql(f"RESTORE TABLE `Application`.People TO TIMESTAMP AS OF '{restore_timestamp}'")
            print("Rollback successful: table restored to previous version.")
        except Exception as restore_err:
            print(f"Rollback failed: {restore_err}")
    # Re‑raise the original exception after rollback attempt
    raise e
