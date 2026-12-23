# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: import required functions and define widgets for input
# ------------------------------------------------------------
from pyspark.sql import functions as F

# COMMAND ----------
# Widget to receive the JSON string containing sensor recordings
dbutils.widgets.text("FullSensorDataArray", "")
full_sensor_data_json = dbutils.widgets.get("FullSensorDataArray").strip()

# COMMAND ----------
# ------------------------------------------------------------
# Helper: JSON validation and help message
# ------------------------------------------------------------
help_message = (
    "JSON sensor data is invalid. An example of what is required is as follows:\n\n"
    '{"Recordings":\n'
    ' [\n'
    '  {"type":"Feature", "geometry": {"type":"Point", "coordinates":[-89.7600464,50.4742420] }, '
    '"properties":{"rego":"WWI-321-A","sensor":1,"when":"2016-01-01T07:00:00","temp":3.96}},\n'
    '  {"type":"Feature", "geometry": {"type":"Point", "coordinates":[-89.7600464,50.4742420] }, '
    '"properties":{"rego":"WWI-321-A","sensor":2,"when":"2016-01-01T07:00:00","temp":3.98}}\n'
    ' ]\n'
    '}'
)

# COMMAND ----------
# Simple validation: try to parse the JSON string with Spark.
# If parsing fails, we consider the input invalid.
try:
    # Create a single‑row DataFrame containing the raw JSON string
    raw_json_df = spark.createDataFrame([(full_sensor_data_json,)], ["json_str"])

    # Parse the top‑level object; we only need to know whether it is valid JSON.
    parsed_df = raw_json_df.select(F.from_json(F.col("json_str"), "struct<Recordings:array<string>>").alias("data"))
    # If the resulting struct is null, the JSON was not valid.
    if parsed_df.filter(F.col("data").isNull()).count() > 0:
        raise ValueError("Invalid JSON")
except Exception as e:
    # Print the help message and stop execution
    print(help_message)
    raise Exception("FullSensorDataArray must be valid JSON data") from e

# COMMAND ----------
# ------------------------------------------------------------
# Main logic: explode the Recordings array and insert into target table
# ------------------------------------------------------------
try:
    # Read the JSON string as a DataFrame; this allows us to use Spark's JSON functions.
    import json
    text, readings = full_sensor_data_json, []
    at = text.index("[", text.index('"Recordings"')) + 1
    for _ in json.loads(text)["Recordings"]:
        start = text.index("{", at)
        at = json.JSONDecoder().raw_decode(text, start)[1]
        readings.append(text[start:at])
    sensor_json_df = spark.createDataFrame([(readings,)], "Recordings array<string>")

    # Explode the Recordings array to obtain one row per sensor recording
    exploded_df = sensor_json_df.select(
        F.explode(F.col("Recordings")).alias("rec")
    )

    # Extract required fields and cast to appropriate types
    vehicle_temps_df = exploded_df.select(
        F.get_json_object("rec", "$.properties.rego").alias("VehicleRegistration"),
        F.get_json_object("rec", "$.properties.sensor").cast("int").alias("ChillerSensorNumber"),
        F.get_json_object("rec", "$.properties.when").cast("timestamp").alias("RecordedWhen"),
        F.get_json_object("rec", "$.properties.temp").cast("decimal(18,2)").alias("Temperature"),
        # Store the full JSON object for the recording as a string
        F.col("rec").alias("FullSensorData"),
        F.lit(False).alias("IsCompressed"),
        F.lit(None).cast("binary").alias("CompressedSensorData")
    )

    # Insert the transformed data into the Delta table
    # Using `append` mode ensures new rows are added without overwriting existing data.
    vehicle_temps_df.write.format("delta").mode("append").saveAsTable("Warehouse.VehicleTemperatures")

    # Check if any rows were inserted; if none, issue a warning.
    inserted_count = vehicle_temps_df.count()
    if inserted_count == 0:
        print("Warning: No valid sensor data found")
        print(help_message)

except Exception as exec_err:
    # ------------------------------------------------------------
    # Error handling: simulate transaction rollback (not fully supported)
    # ------------------------------------------------------------
    # In Databricks Delta Lake we cannot roll back a partial INSERT directly.
    # As an alternative, one could delete rows inserted during this run
    # based on a temporal column or a staging flag. Here we simply re‑raise
    # the exception after printing the help message.
    print(help_message)
    raise exec_err

# COMMAND ----------
# ------------------------------------------------------------
# End of procedure logic – optionally return the newly inserted rows
# ------------------------------------------------------------
# Note: In the original T‑SQL procedure a SELECT * was returned.
# We replicate that behaviour by reading back the rows that match the
# provided JSON payload (joined on VehicleRegistration and RecordedWhen).
try:
    # Build a temporary view of the parsed JSON to use for filtering
    vehicle_temps_df.createOrReplaceTempView("new_sensor_records")

    result_df = spark.sql("""
        SELECT vt.*
        FROM Warehouse.VehicleTemperatures vt
        JOIN new_sensor_records nsr
          ON vt.VehicleRegistration = nsr.VehicleRegistration
         AND vt.RecordedWhen = nsr.RecordedWhen
    """)

    display(result_df)
except Exception:
    # If the result view cannot be created (e.g., because no rows were inserted),
    # simply skip the display step.
    pass

# COMMAND ----------
# ------------------------------------------------------------
# Cleanup (optional)
# ------------------------------------------------------------
# If a temporary view was created, drop it to avoid name clashes in later cells.
spark.catalog.dropTempView("new_sensor_records")