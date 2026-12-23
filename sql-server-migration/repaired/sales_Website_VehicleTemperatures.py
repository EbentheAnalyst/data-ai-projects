# Databricks notebook source
# COMMAND ----------
# Import Spark functions if needed for future transformations
from pyspark.sql import functions as F

# COMMAND ----------
# If you later need to decompress sensor data, define a UDF here.
# Example (replace with actual decompression logic):
# @F.udf(returnType=F.StringType())
# def my_decompress_udf(compressed_data):
#     # Decompression logic goes here
#     return None  # placeholder

# SQL Server compresses with gzip and stores this text as UTF-16.
spark.sql("""
CREATE OR REPLACE FUNCTION Website.Decompress(data BINARY) RETURNS STRING LANGUAGE PYTHON AS $$
import gzip
return None if data is None else gzip.decompress(bytes(data)).decode("utf-16-le")
$$
""")
# Create or replace the view `Website.VehicleTemperatures` in Databricks.
spark.sql(
    """
    CREATE OR REPLACE VIEW Website.VehicleTemperatures AS
    SELECT
        vt.VehicleTemperatureID,
        vt.VehicleRegistration,
        vt.ChillerSensorNumber,
        vt.RecordedWhen,
        vt.Temperature,
        CASE
            WHEN vt.IsCompressed = true THEN
                Website.Decompress(vt.CompressedSensorData)
            ELSE vt.FullSensorData
        END AS FullSensorData
    FROM Warehouse.VehicleTemperatures vt
    """
)
