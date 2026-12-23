# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: import required functions and define widgets for inputs
# ------------------------------------------------------------
from pyspark.sql import functions as F
from pyspark.sql.window import Window

# COMMAND ----------
# Create widgets to accept the cutoff timestamps
dbutils.widgets.text("LastCutoff", "2023-01-01 00:00:00")   # default example value
dbutils.widgets.text("NewCutoff", "2023-04-01 00:00:00")    # default example value

# COMMAND ----------
# Retrieve widget values
last_cutoff_str = dbutils.widgets.get("LastCutoff")
new_cutoff_str = dbutils.widgets.get("NewCutoff")

# COMMAND ----------
# Build timestamp literals for Spark SQL
last_cutoff = f"timestamp('{last_cutoff_str}')"
new_cutoff = f"timestamp('{new_cutoff_str}')"

# COMMAND ----------
# Constant representing the “end of time” used later in the UPDATE logic
END_OF_TIME_STR = "9999-12-31 23:59:59.9999999"

# COMMAND ----------
# ------------------------------------------------------------
# Step 1: Create a temporary Delta table to hold intermediate results
# ------------------------------------------------------------
spark.sql("""
CREATE OR REPLACE TABLE StockItemChanges_temp (
    `WWI Stock Item ID` INT,
    `Stock Item` STRING,
    Color STRING,
    `Selling Package` STRING,
    `Buying Package` STRING,
    Brand STRING,
    Size STRING,
    `Lead Time Days` INT,
    `Quantity Per Outer` INT,
    `Is Chiller Stock` BOOLEAN,
    Barcode STRING,
    `Tax Rate` DECIMAL(18,3),
    `Unit Price` DECIMAL(18,2),
    `Recommended Retail Price` DECIMAL(18,2),
    `Typical Weight Per Unit` DECIMAL(18,3),
    Photo BINARY,
    `Valid From` TIMESTAMP,
    `Valid To` TIMESTAMP
) TBLPROPERTIES ('delta.columnMapping.mode' = 'name')
""")

# COMMAND ----------
# ------------------------------------------------------------
# Step 2: Populate the temporary table
# ------------------------------------------------------------
spark.sql(f"""
INSERT INTO StockItemChanges_temp
SELECT
    si.StockItemID               AS `WWI Stock Item ID`,
    si.StockItemName             AS `Stock Item`,
    c.ColorName                  AS Color,
    spt.PackageTypeName          AS `Selling Package`,
    bpt.PackageTypeName          AS `Buying Package`,
    si.Brand                     AS Brand,
    si.Size                      AS Size,
    si.LeadTimeDays              AS `Lead Time Days`,
    si.QuantityPerOuter          AS `Quantity Per Outer`,
    si.IsChillerStock            AS `Is Chiller Stock`,
    si.Barcode                   AS Barcode,
    si.LeadTimeDays              AS `Tax Rate`,   -- the original really does this; si.TaxRate looks like what was meant
    si.UnitPrice                 AS `Unit Price`,
    si.RecommendedRetailPrice    AS `Recommended Retail Price`,
    si.TypicalWeightPerUnit      AS `Typical Weight Per Unit`,
    si.Photo                     AS Photo,
    si.ValidFrom                 AS `Valid From`,
    NULL                         AS `Valid To`
FROM (
    SELECT StockItemID, ValidFrom
    FROM Warehouse.StockItems_Archive
    WHERE ValidFrom > {last_cutoff} AND ValidFrom <= {new_cutoff}
    UNION ALL
    SELECT StockItemID, ValidFrom
    FROM Warehouse.StockItems
    WHERE ValidFrom > {last_cutoff} AND ValidFrom <= {new_cutoff}
) AS src
JOIN (SELECT * FROM Warehouse.StockItems UNION ALL SELECT * FROM Warehouse.StockItems_Archive) AS si
    ON si.StockItemID = src.StockItemID
    AND si.ValidFrom = src.ValidFrom
JOIN (SELECT * FROM Warehouse.PackageTypes UNION ALL SELECT * FROM Warehouse.PackageTypes_Archive) AS spt
    ON si.UnitPackageID = spt.PackageTypeID
    AND spt.ValidFrom <= si.ValidFrom AND spt.ValidTo > si.ValidFrom
JOIN (SELECT * FROM Warehouse.PackageTypes UNION ALL SELECT * FROM Warehouse.PackageTypes_Archive) AS bpt
    ON si.OuterPackageID = bpt.PackageTypeID
    AND bpt.ValidFrom <= si.ValidFrom AND bpt.ValidTo > si.ValidFrom
LEFT JOIN (SELECT * FROM Warehouse.Colors UNION ALL SELECT * FROM Warehouse.Colors_Archive) AS c
    ON si.ColorID = c.ColorID
    AND c.ValidFrom <= si.ValidFrom AND c.ValidTo > si.ValidFrom
""")

# COMMAND ----------
# ------------------------------------------------------------
# Step 3: Compute the "Valid To" column using a window function
# ------------------------------------------------------------
stock_df = spark.table("StockItemChanges_temp")

# COMMAND ----------
window_spec = Window.partitionBy(F.col("`WWI Stock Item ID`")).orderBy(F.col("`Valid From`"))

# COMMAND ----------
stock_with_valid_to = (
    stock_df
    .withColumn(
        "Valid To",
        F.coalesce(
            F.lead(F.col("`Valid From`")).over(window_spec),
            F.lit(END_OF_TIME_STR).cast("timestamp")
        )
    )
)

# COMMAND ----------
# Overwrite the temporary table with the new values
stock_with_valid_to.write.mode("overwrite").saveAsTable("StockItemChanges_temp")

# COMMAND ----------
# ------------------------------------------------------------
# Step 4: Final SELECT with null‑handling (ISNULL -> NVL)
# ------------------------------------------------------------
final_df = spark.sql("""
SELECT
    `WWI Stock Item ID`,
    `Stock Item`,
    NVL(Color, 'N/A')                     AS Color,
    `Selling Package`,
    `Buying Package`,
    NVL(Brand, 'N/A')                     AS Brand,
    NVL(Size, 'N/A')                      AS Size,
    `Lead Time Days`,
    `Quantity Per Outer`,
    `Is Chiller Stock`,
    NVL(Barcode, 'N/A')                   AS Barcode,
    `Tax Rate`,
    `Unit Price`,
    `Recommended Retail Price`,
    `Typical Weight Per Unit`,
    Photo,
    `Valid From`,
    `Valid To`
FROM StockItemChanges_temp
ORDER BY `Valid From`
""")

# COMMAND ----------
display(final_df)

# COMMAND ----------
# ------------------------------------------------------------
# Cleanup: Drop the temporary table
# ------------------------------------------------------------
spark.sql("DROP TABLE IF EXISTS StockItemChanges_temp")
