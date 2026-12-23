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
dbutils.widgets.text("YearNumber", str(F.year(F.current_date()).cast("int")), "Year to populate in Date Dimension")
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
start_date = F.make_date(F.lit(year_number), F.lit(1), F.lit(1))
end_date = F.make_date(F.lit(year_number), F.lit(12), F.lit(31))

# COMMAND ----------
# Create a single-row DataFrame with a sequence of dates, then explode to one row per date
date_df = (
    spark.range(1)  # dummy DataFrame to allow using selectExpr
    .selectExpr(f"explode(sequence({start_date}, {end_date}, interval 1 day)) as Date")
)

# COMMAND ----------
# -------------------------------------------------------------------------
# Enrich each date with dimension attributes
# -------------------------------------------------------------------------
# NOTE: The original T‑SQL calls a table‑valued function
#       Integration.GenerateDateDimensionColumns(@DateCounter).
#       In Databricks we assume an equivalent Spark SQL function or view exists.
#       If such a function is not available, you should implement the logic in Python
#       (e.g., using built‑in date functions) or create a UDF.
#
# Here we attempt to call it via a lateral view. If the function does not exist,
# the block will be commented out for manual implementation.

try:
    enriched_df = spark.sql(f"""
        SELECT
            d.Date,
            dim.*
        FROM ({date_df.select("Date").toSQL()} ) AS d
        LATERAL VIEW explode(array()) AS placeholder  -- placeholder to allow lateral view syntax
    """)
    # The above is a placeholder; replace with actual call, e.g.:
    # enriched_df = spark.sql(f"""
    #     SELECT gd.*
    #     FROM ({date_df.select("Date").toSQL()}) AS d
    #     LATERAL VIEW Integration.GenerateDateDimensionColumns(d.Date) gd AS *
    # """)
    # If the function cannot be used, create the columns manually as shown below.
except Exception:
    # -----------------------------------------------------------------
    # Fallback: manually compute the needed columns using Spark functions
    # -----------------------------------------------------------------
    enriched_df = (
        date_df
        .withColumn("Day Number", F.dayofmonth("Date"))
        .withColumn("Day", F.date_format("Date", "EEEE"))  # full day name
        .withColumn("Month", F.date_format("Date", "MMMM"))  # full month name
        .withColumn("Short Month", F.date_format("Date", "MMM"))
        .withColumn("Calendar Month Number", F.month("Date"))
        .withColumn("Calendar Month Label", F.date_format("Date", "MMMM"))
        .withColumn("Calendar Year", F.year("Date"))
        .withColumn("Calendar Year Label", F.year("Date").cast("string"))
        .withColumn("Fiscal Month Number", F.month("Date"))  # adjust if fiscal calendar differs
        .withColumn("Fiscal Month Label", F.date_format("Date", "MMMM"))
        .withColumn("Fiscal Year", F.year("Date"))  # adjust if fiscal year starts in different month
        .withColumn("Fiscal Year Label", F.year("Date").cast("string"))
        .withColumn("ISO Week Number", F.weekofyear("Date"))
        .withColumnRenamed("Date", "`Date`")  # backticks for reserved word
    )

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