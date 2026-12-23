# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: import required modules and define widgets for parameters
# ------------------------------------------------------------
dbutils.widgets.text("LastCutoff", "2000-01-01T00:00:00")   # default placeholder
dbutils.widgets.text("NewCutoff", "2100-01-01T00:00:00")   # default placeholder

# COMMAND ----------
# Retrieve widget values and convert to timestamps
from pyspark.sql.types import TimestampType
last_cutoff_str = dbutils.widgets.get("LastCutoff")
new_cutoff_str = dbutils.widgets.get("NewCutoff")

# COMMAND ----------
# Convert string inputs to timestamp literals for Spark SQL usage
# Spark SQL can parse ISO‑8601 timestamps directly in queries
last_cutoff_ts = f"timestamp('{last_cutoff_str}')"
new_cutoff_ts = f"timestamp('{new_cutoff_str}')"

# COMMAND ----------
# ------------------------------------------------------------
# Helper constants (used later in the script)
# ------------------------------------------------------------
END_OF_TIME = "9999-12-31 23:59:59.9999999"
INITIAL_LOAD_DATE = "2013-01-01"

# COMMAND ----------
# ------------------------------------------------------------
# Create a Delta table to hold the intermediate results
# (replaces the T‑SQL temporary table #CustomerChanges)
# ------------------------------------------------------------
spark.sql("""
DROP TABLE IF EXISTS CustomerChanges
""")
spark.sql(f"""
CREATE TABLE CustomerChanges (
    `WWI Customer ID` INT,
    Customer STRING,
    `Bill To Customer` STRING,
    Category STRING,
    `Buying Group` STRING,
    `Primary Contact` STRING,
    `Postal Code` STRING,
    `Valid From` TIMESTAMP,
    `Valid To` TIMESTAMP
) USING DELTA TBLPROPERTIES ('delta.columnMapping.mode' = 'name')
""")

# COMMAND ----------
# ------------------------------------------------------------
# NOTE:
# The original T‑SQL uses CURSORs and the temporal clause
#   FROM <table> FOR SYSTEM_TIME AS OF @ValidFrom
# Databricks does not support that exact syntax.
# If the source tables are Delta tables you can achieve a similar
# effect with Delta time‑travel (e.g. SELECT * FROM table VERSION AS OF <ts>)
# or by joining on the version columns (ValidFrom / ValidTo) manually.
# Below we provide a set‑based approximation: for each change we
#   1) identify the distinct ValidFrom timestamps that fall within the
#      requested window, and
#   2) for each timestamp we join the latest version of the related tables
#      that was valid at that point in time.
# ------------------------------------------------------------

# ------------------------------------------------------------
# 1) Buying Group changes
# ------------------------------------------------------------
spark.sql(f"""
INSERT INTO CustomerChanges
SELECT
    c.CustomerID               AS `WWI Customer ID`,
    c.CustomerName              AS Customer,
    bt.CustomerName             AS `Bill To Customer`,
    cc.CustomerCategoryName     AS Category,
    bg.BuyingGroupName          AS `Buying Group`,
    p.FullName                  AS `Primary Contact`,
    c.DeliveryPostalCode        AS `Postal Code`,
    c.ValidFrom                 AS `Valid From`,
    c.ValidTo                   AS `Valid To`
FROM (
    -- Identify all buying‑group change timestamps in the window
    SELECT BuyingGroupID, ValidFrom
    FROM Sales.BuyingGroups_Archive
    WHERE ValidFrom > {last_cutoff_ts}
      AND ValidFrom <= {new_cutoff_ts}
      AND ValidFrom <> DATE('{INITIAL_LOAD_DATE}')
    UNION ALL
    SELECT BuyingGroupID, ValidFrom
    FROM Sales.BuyingGroups
    WHERE ValidFrom > {last_cutoff_ts}
      AND ValidFrom <= {new_cutoff_ts}
      AND ValidFrom <> DATE('{INITIAL_LOAD_DATE}')
) AS bg_change
JOIN (SELECT * FROM Sales.BuyingGroups UNION ALL SELECT * FROM Sales.BuyingGroups_Archive) AS bg
  ON bg.BuyingGroupID = bg_change.BuyingGroupID
  AND bg.ValidFrom <= bg_change.ValidFrom
  AND (bg.ValidTo IS NULL OR bg.ValidTo > bg_change.ValidFrom)
JOIN (SELECT * FROM Sales.Customers UNION ALL SELECT * FROM Sales.Customers_Archive) AS c
  ON c.BuyingGroupID = bg.BuyingGroupID
  AND c.ValidFrom <= bg_change.ValidFrom
  AND (c.ValidTo IS NULL OR c.ValidTo > bg_change.ValidFrom)
JOIN (SELECT * FROM Sales.Customers UNION ALL SELECT * FROM Sales.Customers_Archive) AS bt
  ON c.BillToCustomerID = bt.CustomerID
  AND bt.ValidFrom <= bg_change.ValidFrom
  AND (bt.ValidTo IS NULL OR bt.ValidTo > bg_change.ValidFrom)
JOIN (SELECT * FROM Sales.CustomerCategories UNION ALL SELECT * FROM Sales.CustomerCategories_Archive) AS cc
  ON c.CustomerCategoryID = cc.CustomerCategoryID
  AND cc.ValidFrom <= bg_change.ValidFrom
  AND (cc.ValidTo IS NULL OR cc.ValidTo > bg_change.ValidFrom)
JOIN (SELECT * FROM `Application`.People UNION ALL SELECT * FROM `Application`.People_Archive) AS p
  ON c.PrimaryContactPersonID = p.PersonID
  AND p.ValidFrom <= bg_change.ValidFrom
  AND (p.ValidTo IS NULL OR p.ValidTo > bg_change.ValidFrom)
""")

# COMMAND ----------
# ------------------------------------------------------------
# 2) Customer Category changes
# ------------------------------------------------------------
spark.sql(f"""
INSERT INTO CustomerChanges
SELECT
    c.CustomerID               AS `WWI Customer ID`,
    c.CustomerName              AS Customer,
    bt.CustomerName             AS `Bill To Customer`,
    cc.CustomerCategoryName     AS Category,
    bg.BuyingGroupName          AS `Buying Group`,
    p.FullName                  AS `Primary Contact`,
    c.DeliveryPostalCode        AS `Postal Code`,
    c.ValidFrom                 AS `Valid From`,
    c.ValidTo                   AS `Valid To`
FROM (
    SELECT CustomerCategoryID, ValidFrom
    FROM Sales.CustomerCategories_Archive
    WHERE ValidFrom > {last_cutoff_ts}
      AND ValidFrom <= {new_cutoff_ts}
      AND ValidFrom <> DATE('{INITIAL_LOAD_DATE}')
    UNION ALL
    SELECT CustomerCategoryID, ValidFrom
    FROM Sales.CustomerCategories
    WHERE ValidFrom > {last_cutoff_ts}
      AND ValidFrom <= {new_cutoff_ts}
      AND ValidFrom <> DATE('{INITIAL_LOAD_DATE}')
) AS cc_change
JOIN (SELECT * FROM Sales.CustomerCategories UNION ALL SELECT * FROM Sales.CustomerCategories_Archive) AS cc
  ON cc.CustomerCategoryID = cc_change.CustomerCategoryID
  AND cc.ValidFrom <= cc_change.ValidFrom
  AND (cc.ValidTo IS NULL OR cc.ValidTo > cc_change.ValidFrom)
JOIN (SELECT * FROM Sales.Customers UNION ALL SELECT * FROM Sales.Customers_Archive) AS c
  ON c.CustomerCategoryID = cc.CustomerCategoryID
  AND c.ValidFrom <= cc_change.ValidFrom
  AND (c.ValidTo IS NULL OR c.ValidTo > cc_change.ValidFrom)
JOIN (SELECT * FROM Sales.BuyingGroups UNION ALL SELECT * FROM Sales.BuyingGroups_Archive) AS bg
  ON c.BuyingGroupID = bg.BuyingGroupID
  AND bg.ValidFrom <= cc_change.ValidFrom
  AND (bg.ValidTo IS NULL OR bg.ValidTo > cc_change.ValidFrom)
JOIN (SELECT * FROM Sales.Customers UNION ALL SELECT * FROM Sales.Customers_Archive) AS bt
  ON c.BillToCustomerID = bt.CustomerID
  AND bt.ValidFrom <= cc_change.ValidFrom
  AND (bt.ValidTo IS NULL OR bt.ValidTo > cc_change.ValidFrom)
JOIN (SELECT * FROM `Application`.People UNION ALL SELECT * FROM `Application`.People_Archive) AS p
  ON c.PrimaryContactPersonID = p.PersonID
  AND p.ValidFrom <= cc_change.ValidFrom
  AND (p.ValidTo IS NULL OR p.ValidTo > cc_change.ValidFrom)
""")

# COMMAND ----------
# ------------------------------------------------------------
# 3) Direct Customer changes
# ------------------------------------------------------------
spark.sql(f"""
INSERT INTO CustomerChanges
SELECT
    c.CustomerID               AS `WWI Customer ID`,
    c.CustomerName              AS Customer,
    bt.CustomerName             AS `Bill To Customer`,
    cc.CustomerCategoryName     AS Category,
    bg.BuyingGroupName          AS `Buying Group`,
    p.FullName                  AS `Primary Contact`,
    c.DeliveryPostalCode        AS `Postal Code`,
    c.ValidFrom                 AS `Valid From`,
    c.ValidTo                   AS `Valid To`
FROM (
    SELECT CustomerID, ValidFrom
    FROM Sales.Customers_Archive
    WHERE ValidFrom > {last_cutoff_ts}
      AND ValidFrom <= {new_cutoff_ts}
    UNION ALL
    SELECT CustomerID, ValidFrom
    FROM Sales.Customers
    WHERE ValidFrom > {last_cutoff_ts}
      AND ValidFrom <= {new_cutoff_ts}
) AS cust_change
JOIN (SELECT * FROM Sales.Customers UNION ALL SELECT * FROM Sales.Customers_Archive) AS c
  ON c.CustomerID = cust_change.CustomerID
  AND c.ValidFrom <= cust_change.ValidFrom
  AND (c.ValidTo IS NULL OR c.ValidTo > cust_change.ValidFrom)
JOIN (SELECT * FROM Sales.BuyingGroups UNION ALL SELECT * FROM Sales.BuyingGroups_Archive) AS bg
  ON c.BuyingGroupID = bg.BuyingGroupID
  AND bg.ValidFrom <= cust_change.ValidFrom
  AND (bg.ValidTo IS NULL OR bg.ValidTo > cust_change.ValidFrom)
JOIN (SELECT * FROM Sales.CustomerCategories UNION ALL SELECT * FROM Sales.CustomerCategories_Archive) AS cc
  ON c.CustomerCategoryID = cc.CustomerCategoryID
  AND cc.ValidFrom <= cust_change.ValidFrom
  AND (cc.ValidTo IS NULL OR cc.ValidTo > cust_change.ValidFrom)
JOIN (SELECT * FROM Sales.Customers UNION ALL SELECT * FROM Sales.Customers_Archive) AS bt
  ON c.BillToCustomerID = bt.CustomerID
  AND bt.ValidFrom <= cust_change.ValidFrom
  AND (bt.ValidTo IS NULL OR bt.ValidTo > cust_change.ValidFrom)
JOIN (SELECT * FROM `Application`.People UNION ALL SELECT * FROM `Application`.People_Archive) AS p
  ON c.PrimaryContactPersonID = p.PersonID
  AND p.ValidFrom <= cust_change.ValidFrom
  AND (p.ValidTo IS NULL OR p.ValidTo > cust_change.ValidFrom)
""")

# COMMAND ----------
# ------------------------------------------------------------
# NOTE: The original script creates a non‑clustered index on the
# temporary table. Delta Lake does not support user‑defined indexes,
# so this step is omitted. If performance is a concern, consider
# partitioning or Z‑ordering the Delta table.
# ------------------------------------------------------------

# ------------------------------------------------------------
# Update the Valid To column based on the next change for the same
# customer (set to the earliest later Valid From, otherwise END_OF_TIME)
# ------------------------------------------------------------
# Because Delta does not allow joins in UPDATE, we use a MERGE
# that writes the calculated values back to the table.
# First compute the desired ValidTo values in a temporary view.
spark.sql(f"""
CREATE OR REPLACE TEMP VIEW CustomerChanges_WithNext AS
SELECT
    cc.`WWI Customer ID`, cc.`Valid From`,
    LEAD(`Valid From`) OVER (
        PARTITION BY `WWI Customer ID`
        ORDER BY `Valid From`
    ) AS next_valid_from
FROM (SELECT DISTINCT `WWI Customer ID`, `Valid From` FROM CustomerChanges) cc
""")

# COMMAND ----------
spark.sql(f"""
MERGE INTO CustomerChanges AS target
USING (
    SELECT
        `WWI Customer ID`,
        `Valid From`,
        CASE
            WHEN next_valid_from IS NOT NULL
                THEN next_valid_from
            ELSE timestamp('{END_OF_TIME}')
        END AS new_valid_to
    FROM CustomerChanges_WithNext
) AS src
ON target.`WWI Customer ID` = src.`WWI Customer ID` AND target.`Valid From` = src.`Valid From`
WHEN MATCHED THEN UPDATE SET target.`Valid To` = src.new_valid_to
""")

# COMMAND ----------
# ------------------------------------------------------------
# Return the final result set ordered by Valid From
# ------------------------------------------------------------
final_df = spark.sql("""
SELECT
    `WWI Customer ID`,
    Customer,
    `Bill To Customer`,
    Category,
    `Buying Group`,
    `Primary Contact`,
    `Postal Code`,
    `Valid From`,
    `Valid To`
FROM CustomerChanges
ORDER BY `Valid From`
""")
display(final_df)

# COMMAND ----------
# ------------------------------------------------------------
# Cleanup: drop the intermediate Delta table
# ------------------------------------------------------------
spark.sql("DROP TABLE IF EXISTS CustomerChanges")
