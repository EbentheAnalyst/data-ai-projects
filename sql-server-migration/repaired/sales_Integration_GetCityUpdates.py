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
) TBLPROPERTIES ('delta.columnMapping.mode' = 'name')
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
# For each change, take the city as it was at that moment, from the current and the archive tables.
# ------------------------------------------------------------
for changes, match in ((country_changes_df, "co.CountryID"), (stateprov_changes_df, "sp.StateProvinceID"), (city_changes_df, "c.CityID")):
    changes.createOrReplaceTempView("changes")
    spark.sql(f"""
        INSERT INTO Integration_CityChanges
        SELECT c.CityID, c.CityName, sp.StateProvinceName, co.CountryName, co.Continent, sp.SalesTerritory, co.Region, co.Subregion,
               ST_ASTEXT(c.Location), COALESCE(c.LatestRecordedPopulation, 0), e.ValidFrom, NULL
        FROM changes AS e
        CROSS JOIN (SELECT * FROM Application.Cities UNION ALL SELECT * FROM Application.Cities_Archive) AS c
        JOIN (SELECT * FROM Application.StateProvinces UNION ALL SELECT * FROM Application.StateProvinces_Archive) AS sp ON c.StateProvinceID = sp.StateProvinceID
        JOIN (SELECT * FROM Application.Countries UNION ALL SELECT * FROM Application.Countries_Archive) AS co ON sp.CountryID = co.CountryID
        WHERE {match} = e.EntityID
          AND c.ValidFrom <= e.ValidFrom AND c.ValidTo > e.ValidFrom
          AND sp.ValidFrom <= e.ValidFrom AND sp.ValidTo > e.ValidFrom
          AND co.ValidFrom <= e.ValidFrom AND co.ValidTo > e.ValidFrom
    """)

# COMMAND ----------
# ------------------------------------------------------------
# Compute the `Valid To` column.
# ------------------------------------------------------------
spark.sql("""
CREATE OR REPLACE TEMP VIEW city_with_valid_to AS
SELECT c.* EXCEPT (`Valid To`), COALESCE(n.next_from, TIMESTAMP'9999-12-31 23:59:59.999999') AS `Valid To`
FROM Integration_CityChanges AS c
JOIN (SELECT `WWI City ID`, `Valid From`, LEAD(`Valid From`) OVER (PARTITION BY `WWI City ID` ORDER BY `Valid From`) AS next_from
      FROM (SELECT DISTINCT `WWI City ID`, `Valid From` FROM Integration_CityChanges)) AS n
  ON n.`WWI City ID` = c.`WWI City ID` AND n.`Valid From` = c.`Valid From`
""")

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
    `Location` AS geography,
    `Latest Recorded Population`,
    `Valid From`,
    `Valid To`
FROM city_with_valid_to
ORDER BY `Valid From`
""")
display(final_df)

# COMMAND ----------
# ------------------------------------------------------------
# Cleanup: drop the intermediate Delta table.
# ------------------------------------------------------------
spark.sql("DROP TABLE IF EXISTS Integration_CityChanges")
