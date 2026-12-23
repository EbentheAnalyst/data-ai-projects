# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: define widgets for procedure parameters
# ------------------------------------------------------------
dbutils.widgets.text("LastCutoff", "2023-01-01T00:00:00")
dbutils.widgets.text("NewCutoff", "2023-12-31T23:59:59")
dbutils.widgets.text("EndOfTime", "9999-12-31 23:59:59.9999999")  # constant used in the original proc

# COMMAND ----------
# Retrieve widget values
last_cutoff_str = dbutils.widgets.get("LastCutoff")
new_cutoff_str = dbutils.widgets.get("NewCutoff")
end_of_time_str = dbutils.widgets.get("EndOfTime")

# COMMAND ----------
# Convert to timestamps that Spark can understand
last_cutoff_ts = spark.sql(f"SELECT cast('{last_cutoff_str}' AS timestamp) as ts").collect()[0]["ts"]
new_cutoff_ts = spark.sql(f"SELECT cast('{new_cutoff_str}' AS timestamp) as ts").collect()[0]["ts"]
end_of_time_ts = spark.sql(f"SELECT cast('{end_of_time_str}' AS timestamp) as ts").collect()[0]["ts"]

# COMMAND ----------
# ------------------------------------------------------------
# Create a Delta table to hold the intermediate results.
# ------------------------------------------------------------
spark.sql("""
CREATE OR REPLACE TABLE Integration_CityChanges (
    `WWI City ID` INT,
    City STRING,
    `State Province` STRING,
    Country STRING,
    Continent STRING,
    `Sales Territory` STRING,
    Region STRING,
    Subregion STRING,
    `Location` STRING,                       -- geography is stored as WKT string in Delta
    `Latest Recorded Population` BIGINT,
    `Valid From` TIMESTAMP,
    `Valid To` TIMESTAMP
)
""")

# COMMAND ----------
# ------------------------------------------------------------
# Helper: produce DataFrames with distinct (EntityID, ValidFrom) rows.
# ------------------------------------------------------------
country_changes_df = spark.sql(f"""
SELECT co.CountryID AS EntityID, co.ValidFrom
FROM Application.Countries_Archive AS co
WHERE co.ValidFrom > cast('{last_cutoff_str}' AS timestamp)
  AND co.ValidFrom <= cast('{new_cutoff_str}' AS timestamp)
  AND co.ValidFrom <> DATE '2013-01-01'
UNION ALL
SELECT co.CountryID AS EntityID, co.ValidFrom
FROM Application.Countries AS co
WHERE co.ValidFrom > cast('{last_cutoff_str}' AS timestamp)
  AND co.ValidFrom <= cast('{new_cutoff_str}' AS timestamp)
  AND co.ValidFrom <> DATE '2013-01-01'
""")

# COMMAND ----------
stateprov_changes_df = spark.sql(f"""
SELECT sp.StateProvinceID AS EntityID, sp.ValidFrom
FROM Application.StateProvinces_Archive AS sp
WHERE sp.ValidFrom > cast('{last_cutoff_str}' AS timestamp)
  AND sp.ValidFrom <= cast('{new_cutoff_str}' AS timestamp)
  AND sp.ValidFrom <> DATE '2013-01-01'
UNION ALL
SELECT sp.StateProvinceID AS EntityID, sp.ValidFrom
FROM Application.StateProvinces AS sp
WHERE sp.ValidFrom > cast('{last_cutoff_str}' AS timestamp)
  AND sp.ValidFrom <= cast('{new_cutoff_str}' AS timestamp)
  AND sp.ValidFrom <> DATE '2013-01-01'
""")

# COMMAND ----------
city_changes_df = spark.sql(f"""
SELECT c.CityID AS EntityID, c.ValidFrom
FROM Application.Cities_Archive AS c
WHERE c.ValidFrom > cast('{last_cutoff_str}' AS timestamp)
  AND c.ValidFrom <= cast('{new_cutoff_str}' AS timestamp)
UNION ALL
SELECT c.CityID AS EntityID, c.ValidFrom
FROM Application.Cities AS c
WHERE c.ValidFrom > cast('{last_cutoff_str}' AS timestamp)
  AND c.ValidFrom <= cast('{new_cutoff_str}' AS timestamp)
""")

# COMMAND ----------
# ------------------------------------------------------------
# Function to capture a snapshot of the city dimension as of a given timestamp.
# ------------------------------------------------------------
def city_snapshot_as_of(valid_from_ts: str):
    """
    Returns a DataFrame representing the city, state/province and country
    dimensions as they existed at `valid_from_ts`.
    """
    return spark.sql(f"""
        SELECT
            c.CityID,
            c.CityName AS City,
            sp.StateProvinceID,
            sp.StateProvinceName AS `State Province`,
            co.CountryID,
            co.CountryName AS Country,
            co.Continent,
            sp.SalesTerritory AS `Sales Territory`,
            co.Region,
            co.Subregion,
            c.Location AS `Location`,
            COALESCE(c.LatestRecordedPopulation, 0) AS `Latest Recorded Population`
        FROM Application.Cities TIMESTAMP AS OF '{valid_from_ts}' AS c
        INNER JOIN Application.StateProvinces TIMESTAMP AS OF '{valid_from_ts}' AS sp
            ON c.StateProvinceID = sp.StateProvinceID
        INNER JOIN Application.Countries TIMESTAMP AS OF '{valid_from_ts}' AS co
            ON sp.CountryID = co.CountryID
    """)

# COMMAND ----------
# ------------------------------------------------------------
# Insert rows for Country changes
# ------------------------------------------------------------
for row in country_changes_df.collect():
    country_id = row["EntityID"]
    valid_from = row["ValidFrom"]
    valid_from_str = valid_from.strftime("%Y-%m-%d %H:%M:%S.%f")
    snapshot_df = city_snapshot_as_of(valid_from_str).where(f"CountryID = {country_id}")
    snapshot_with_meta = snapshot_df.selectExpr(
        "`CityID` as `WWI City ID`",
        "City",
        "`State Province`",
        "Country",
        "Continent",
        "`Sales Territory`",
        "Region",
        "Subregion",
        "`Location`",
        "`Latest Recorded Population`",
        f"cast('{valid_from_str}' as timestamp) as `Valid From`",
        "null as `Valid To`"
    )
    snapshot_with_meta.write.format("delta").mode("append").saveAsTable("Integration_CityChanges")

# COMMAND ----------
# ------------------------------------------------------------
# Insert rows for StateProvince changes
# ------------------------------------------------------------
for row in stateprov_changes_df.collect():
    stateprov_id = row["EntityID"]
    valid_from = row["ValidFrom"]
    valid_from_str = valid_from.strftime("%Y-%m-%d %H:%M:%S.%f")
    snapshot_df = city_snapshot_as_of(valid_from_str).where(f"StateProvinceID = {stateprov_id}")
    snapshot_with_meta = snapshot_df.selectExpr(
        "`CityID` as `WWI City ID`",
        "City",
        "`State Province`",
        "Country",
        "Continent",
        "`Sales Territory`",
        "Region",
        "Subregion",
        "`Location`",
        "`Latest Recorded Population`",
        f"cast('{valid_from_str}' as timestamp) as `Valid From`",
        "null as `Valid To`"
    )
    snapshot_with_meta.write.format("delta").mode("append").saveAsTable("Integration_CityChanges")

# COMMAND ----------
# ------------------------------------------------------------
# Insert rows for City changes
# ------------------------------------------------------------
for row in city_changes_df.collect():
    city_id = row["EntityID"]
    valid_from = row["ValidFrom"]
    valid_from_str = valid_from.strftime("%Y-%m-%d %H:%M:%S.%f")
    snapshot_df = city_snapshot_as_of(valid_from_str).where(f"CityID = {city_id}")
    snapshot_with_meta = snapshot_df.selectExpr(
        "`CityID` as `WWI City ID`",
        "City",
        "`State Province`",
        "Country",
        "Continent",
        "`Sales Territory`",
        "Region",
        "Subregion",
        "`Location`",
        "`Latest Recorded Population`",
        f"cast('{valid_from_str}' as timestamp) as `Valid From`",
        "null as `Valid To`"
    )
    snapshot_with_meta.write.format("delta").mode("append").saveAsTable("Integration_CityChanges")

# COMMAND ----------
# ------------------------------------------------------------
# Compute the `Valid To` column.
# ------------------------------------------------------------
city_changes_df = spark.table("Integration_CityChanges")

# COMMAND ----------
from pyspark.sql import Window
import pyspark.sql.functions as F

# COMMAND ----------
w = Window.partitionBy(F.col("`WWI City ID`")).orderBy(F.col("`Valid From`"))

# COMMAND ----------
city_with_valid_to = city_changes_df.withColumn(
    "next_valid_from",
    F.lead(F.col("`Valid From`")).over(w)
).withColumn(
    "`Valid To`",
    F.coalesce(F.col("next_valid_from"), F.lit(end_of_time_ts))
).drop("next_valid_from")

# COMMAND ----------
city_with_valid_to.write.format("delta").mode("overwrite").saveAsTable("Integration_CityChanges")

# COMMAND ----------
# ------------------------------------------------------------
# Final result set – ordered by `Valid From`
# ------------------------------------------------------------
final_df = spark.sql("""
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
    `Valid To`
FROM Integration_CityChanges
ORDER BY `Valid From`
""")
display(final_df)

# COMMAND ----------
# ------------------------------------------------------------
# Cleanup: drop the intermediate Delta table.
# ------------------------------------------------------------
spark.sql("DROP TABLE IF EXISTS Integration_CityChanges")
