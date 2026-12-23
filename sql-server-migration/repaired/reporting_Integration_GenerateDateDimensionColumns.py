# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: import required Spark functions for date transformations
# ------------------------------------------------------------
from pyspark.sql import functions as F
from pyspark.sql.types import DateType

# COMMAND ----------
# ------------------------------------------------------------
# Define a Python helper that mimics the T‑SQL table‑valued function
# Integration.GenerateDateDimensionColumns.
# It accepts a date (string or Python date) and returns a DataFrame
# with a single row containing the same columns as the original
# T‑SQL function.
# ------------------------------------------------------------
def generate_date_dimension_columns(date_input):
    """
    Generate date dimension columns for a given date.
    
    Parameters
    ----------
    date_input : str or datetime.date
        The date for which to generate the dimension row. If a string,
        it should be in a format recognisable by Spark (e.g. 'yyyy-MM-dd').

    Returns
    -------
    pyspark.sql.DataFrame
        A DataFrame with one row and the following columns:
        - Date
        - Day Number
        - Day
        - Month
        - Short Month
        - Calendar Month Number
        - Calendar Month Label
        - Calendar Year
        - Calendar Year Label
        - Fiscal Month Number
        - Fiscal Month Label
        - Fiscal Year
        - Fiscal Year Label
        - ISO Week Number
    """
    # Create a one‑row DataFrame containing the input date.
    # Use `to_date` to guarantee Spark DATE type.
    df = spark.createDataFrame(
        [(date_input,)], ["raw_date"]
    ).withColumn("Date", F.to_date(F.col("raw_date"))).drop("raw_date")
    
    # Derive each required column using Spark SQL functions.
    df = df.select(
        F.col("Date"),
        F.dayofmonth(F.col("Date")).alias("Day Number"),
        # The day of the month as text, like DATENAME(day, ...)
        F.dayofmonth(F.col("Date")).cast("string").alias("Day"),
        # Full month name (e.g., January)
        F.date_format(F.col("Date"), "MMMM").alias("Month"),
        # Short month name (first three letters)
        F.date_format(F.col("Date"), "MMM").alias("Short Month"),
        F.month(F.col("Date")).alias("Calendar Month Number"),
        # Calendar Month Label: 'CYyyyy-MMM'
        F.concat_ws(
            "", 
            F.lit("CY"),
            F.year(F.col("Date")).cast("string"),
            F.lit("-"),
            F.date_format(F.col("Date"), "MMM")
        ).alias("Calendar Month Label"),
        F.year(F.col("Date")).alias("Calendar Year"),
        # Calendar Year Label: 'CYyyyy'
        F.concat(F.lit("CY"), F.year(F.col("Date")).cast("string")).alias("Calendar Year Label"),
        # Fiscal Month Number: months 11‑12 map to 1‑2, otherwise month+2
        F.when(F.col("Calendar Month Number").isin(11, 12),
              F.col("Calendar Month Number") - 10
             ).otherwise(F.col("Calendar Month Number") + 2
             ).alias("Fiscal Month Number"),
        # Fiscal Month Label: 'FYyyyy-MMM' where fiscal year may shift
        F.concat_ws(
            "",
            F.lit("FY"),
            F.when(F.col("Calendar Month Number").isin(11, 12),
                  F.year(F.col("Date")) + 1
                 ).otherwise(F.year(F.col("Date"))
            ).cast("string"),
            F.lit("-"),
            F.date_format(F.col("Date"), "MMM")
        ).alias("Fiscal Month Label"),
        # Fiscal Year: shift forward for Nov/Dec
        F.when(F.col("Calendar Month Number").isin(11, 12),
              F.year(F.col("Date")) + 1
             ).otherwise(F.year(F.col("Date"))
        ).alias("Fiscal Year"),
        # Fiscal Year Label: 'FYyyyy'
        F.concat(
            F.lit("FY"),
            F.when(F.col("Calendar Month Number").isin(11, 12),
                  F.year(F.col("Date")) + 1
                 ).otherwise(F.year(F.col("Date"))
            ).cast("string")
        ).alias("Fiscal Year Label"),
        # ISO week number: Spark's `weekofyear` follows ISO week logic.
        F.weekofyear(F.col("Date")).alias("ISO Week Number")
    )
    
    return df
