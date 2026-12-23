# Databricks notebook source
# COMMAND ----------
# -------------------------------------------------------------------------
# Setup: import required modules (Databricks provides Spark session by default)
# -------------------------------------------------------------------------
from pyspark.sql import functions as F

# COMMAND ----------
# -------------------------------------------------------------------------
# Define input widget for the year to populate (default: current year)
# -------------------------------------------------------------------------
dbutils.widgets.text("YearNumber", spark.sql("SELECT string(year(current_date()))").first()[0], "Year to populate in Date Dimension")
year_number = int(dbutils.widgets.get("YearNumber"))

# COMMAND ----------
# -------------------------------------------------------------------------
# Capture the current state of the Dimension.Date Delta table for possible rollback
# -------------------------------------------------------------------------
try:
    # Get the latest commit timestamp from the table's history
    history_row = spark.sql("DESCRIBE HISTORY `Dimension`.`Date` LIMIT 1").collect()[0]
    rollback_timestamp = history_row["timestamp"]
except Exception as e:
    # If the table does not exist or history is unavailable, proceed without rollback capability
    rollback_timestamp = None
    print(f"Warning: Unable to capture history for rollback ({e})")

# COMMAND ----------
# -------------------------------------------------------------------------
# Generate a DataFrame containing every date of the requested year
# -------------------------------------------------------------------------
# Start and end dates for the year
enriched_df = spark.sql(f"""
    SELECT d AS `Date`, day(d) AS `Day Number`, string(day(d)) AS `Day`, date_format(d, 'MMMM') AS `Month`, date_format(d, 'MMM') AS `Short Month`,
           month(d) AS `Calendar Month Number`, 'CY' || year(d) || '-' || date_format(d, 'MMM') AS `Calendar Month Label`,
           year(d) AS `Calendar Year`, 'CY' || year(d) AS `Calendar Year Label`,
           IF(month(d) > 10, month(d) - 10, month(d) + 2) AS `Fiscal Month Number`, 'FY' || fy || '-' || date_format(d, 'MMM') AS `Fiscal Month Label`,
           fy AS `Fiscal Year`, 'FY' || fy AS `Fiscal Year Label`, weekofyear(d) AS `ISO Week Number`
    FROM (SELECT d, year(d) + IF(month(d) > 10, 1, 0) AS fy
          FROM (SELECT explode(sequence(make_date({year_number}, 1, 1), make_date({year_number}, 12, 31))) AS d))
""")

# COMMAND ----------
# -------------------------------------------------------------------------
# Insert only missing dates into the Dimension.Date table
# -------------------------------------------------------------------------
# Use MERGE to avoid duplicate rows (Databricks does not support DELETE with JOIN)
try:
    # Ensure the target table exists; if not, create it with the appropriate schema
    spark.sql("""
        CREATE TABLE IF NOT EXISTS `Dimension`.`Date` (
            `Date` DATE,
            `Day Number` INT,
            `Day` STRING,
            `Month` STRING,
            `Short Month` STRING,
            `Calendar Month Number` INT,
            `Calendar Month Label` STRING,
            `Calendar Year` INT,
            `Calendar Year Label` STRING,
            `Fiscal Month Number` INT,
            `Fiscal Month Label` STRING,
            `Fiscal Year` INT,
            `Fiscal Year Label` STRING,
            `ISO Week Number` INT
        )
        USING DELTA
    """)

    # Register the enriched DataFrame as a temporary view for the MERGE statement
    enriched_df.createOrReplaceTempView("staging_dates")

    # Perform MERGE to insert rows that do not yet exist in the target table
    spark.sql(f"""
        MERGE INTO `Dimension`.`Date` AS target
        USING staging_dates AS source
        ON target.`Date` = source.`Date`
        WHEN NOT MATCHED THEN INSERT *
    """)
except Exception as merge_err:
    # -----------------------------------------------------------------
    # Rollback to the previous version of the table if possible
    # -----------------------------------------------------------------
    if rollback_timestamp is not None:
        try:
            spark.sql(f"RESTORE TABLE `Dimension`.`Date` TO TIMESTAMP AS OF '{rollback_timestamp}'")
            print("Rollback successful: Dimension.Date restored to previous state.")
        except Exception as restore_err:
            print(f"Rollback failed: {restore_err}")
    # Re‑raise the original error to stop notebook execution
    raise merge_err

# COMMAND ----------
# -------------------------------------------------------------------------
# Optionally display the populated rows for verification
# -------------------------------------------------------------------------
result_df = spark.sql(f"""
    SELECT *
    FROM `Dimension`.`Date`
    WHERE YEAR(`Date`) = {year_number}
    ORDER BY `Date`
""")
display(result_df)