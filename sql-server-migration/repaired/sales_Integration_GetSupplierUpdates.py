# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: Define widgets for input parameters and convert them
# ------------------------------------------------------------
dbutils.widgets.text("LastCutoff", "1900-01-01T00:00:00.0000000")
dbutils.widgets.text("NewCutoff", "2100-01-01T00:00:00.0000000")

# COMMAND ----------
# Retrieve widget values as Python variables (datetime strings)
last_cutoff_str = dbutils.widgets.get("LastCutoff")
new_cutoff_str = dbutils.widgets.get("NewCutoff")

# COMMAND ----------
# Convert to timestamps for use in Spark SQL (Spark accepts ISO‑8601 strings)
last_cutoff_ts = f"timestamp('{last_cutoff_str}')"
new_cutoff_ts = f"timestamp('{new_cutoff_str}')"

# COMMAND ----------
# ------------------------------------------------------------
# Constants used in the procedure
# ------------------------------------------------------------
END_OF_TIME = "9999-12-31 23:59:59.9999999"
INITIAL_LOAD_DATE = "2013-01-01"

# COMMAND ----------
# ------------------------------------------------------------
# Create a Delta table that will act as the temporary #SupplierChanges table
# ------------------------------------------------------------
spark.sql("""
CREATE OR REPLACE TABLE Integration.SupplierChanges_Temp (
    WWI_Supplier_ID INT,
    Supplier STRING,
    Category STRING,
    Primary_Contact STRING,
    Supplier_Reference STRING,
    Payment_Days INT,
    Postal_Code STRING,
    Valid_From TIMESTAMP,
    Valid_To TIMESTAMP
)
""")

# COMMAND ----------
try:
    # ------------------------------------------------------------
    # Step 1: Gather Supplier Category change events (equivalent to the first cursor)
    # ------------------------------------------------------------
    category_changes_sql = f"""
    SELECT cc.SupplierCategoryID AS SupplierCategoryID,
           cc.ValidFrom AS ValidFrom
    FROM Purchasing.SupplierCategories_Archive AS cc
    WHERE cc.ValidFrom > {last_cutoff_ts}
      AND cc.ValidFrom <= {new_cutoff_ts}
      AND cc.ValidFrom <> DATE('{INITIAL_LOAD_DATE}')
    UNION ALL
    SELECT cc.SupplierCategoryID,
           cc.ValidFrom
    FROM Purchasing.SupplierCategories AS cc
    WHERE cc.ValidFrom > {last_cutoff_ts}
      AND cc.ValidFrom <= {new_cutoff_ts}
      AND cc.ValidFrom <> DATE('{INITIAL_LOAD_DATE}')
    """
    category_changes_df = spark.sql(category_changes_sql)

    # ------------------------------------------------------------
    # Step 2: Gather Supplier change events (equivalent to the second cursor)
    # ------------------------------------------------------------
    supplier_changes_sql = f"""
    SELECT s.SupplierID AS SupplierID,
           s.ValidFrom AS ValidFrom
    FROM Purchasing.Suppliers_Archive AS s
    WHERE s.ValidFrom > {last_cutoff_ts}
      AND s.ValidFrom <= {new_cutoff_ts}
    UNION ALL
    SELECT s.SupplierID,
           s.ValidFrom
    FROM Purchasing.Suppliers AS s
    WHERE s.ValidFrom > {last_cutoff_ts}
      AND s.ValidFrom <= {new_cutoff_ts}
    """
    supplier_changes_df = spark.sql(supplier_changes_sql)

    # ------------------------------------------------------------
    # Step 3: Materialize the change event sets as temporary views
    # ------------------------------------------------------------
    category_changes_df.createOrReplaceTempView("CategoryChanges")
    supplier_changes_df.createOrReplaceTempView("SupplierChanges")

    # ------------------------------------------------------------
    # Step 4: For each Category change, capture the snapshot of the related
    #         Supplier, SupplierCategory and Primary Contact as of the change time.
    #         Databricks does not support FOR SYSTEM_TIME AS OF, so we emulate it
    #         by selecting rows where the ValidFrom <= change time and
    #         (ValidTo > change time OR ValidTo IS NULL). This assumes the source
    #         tables have `ValidFrom` and `ValidTo` columns that define the
    #         validity period (common in temporal tables).
    # ------------------------------------------------------------
    category_snapshot_sql = f"""
    INSERT INTO Integration.SupplierChanges_Temp
    SELECT
        s.SupplierID               AS WWI_Supplier_ID,
        s.SupplierName             AS Supplier,
        sc.SupplierCategoryName    AS Category,
        p.FullName                 AS Primary_Contact,
        s.SupplierReference        AS Supplier_Reference,
        s.PaymentDays              AS Payment_Days,
        s.DeliveryPostalCode       AS Postal_Code,
        s.ValidFrom                AS Valid_From,
        s.ValidTo                  AS Valid_To
    FROM CategoryChanges AS c
    INNER JOIN (SELECT * FROM Purchasing.Suppliers UNION ALL SELECT * FROM Purchasing.Suppliers_Archive) AS s
        ON s.SupplierCategoryID = c.SupplierCategoryID
        AND s.ValidFrom <= c.ValidFrom
        AND s.ValidTo > c.ValidFrom
    INNER JOIN (SELECT * FROM Purchasing.SupplierCategories UNION ALL SELECT * FROM Purchasing.SupplierCategories_Archive) AS sc
        ON sc.SupplierCategoryID = c.SupplierCategoryID
        AND sc.ValidFrom <= c.ValidFrom
        AND (sc.ValidTo > c.ValidFrom OR sc.ValidTo IS NULL)
    INNER JOIN (SELECT * FROM Application.People UNION ALL SELECT * FROM Application.People_Archive) AS p
        ON p.PersonID = s.PrimaryContactPersonID
        AND p.ValidFrom <= c.ValidFrom
        AND (p.ValidTo > c.ValidFrom OR p.ValidTo IS NULL)
    """
    spark.sql(category_snapshot_sql)

    # ------------------------------------------------------------
    # Step 5: For each Supplier change, capture the snapshot similarly.
    # ------------------------------------------------------------
    supplier_snapshot_sql = f"""
    INSERT INTO Integration.SupplierChanges_Temp
    SELECT
        s.SupplierID               AS WWI_Supplier_ID,
        s.SupplierName             AS Supplier,
        sc.SupplierCategoryName    AS Category,
        p.FullName                 AS Primary_Contact,
        s.SupplierReference        AS Supplier_Reference,
        s.PaymentDays              AS Payment_Days,
        s.DeliveryPostalCode       AS Postal_Code,
        s.ValidFrom                AS Valid_From,
        s.ValidTo                  AS Valid_To
    FROM SupplierChanges AS c
    INNER JOIN (SELECT * FROM Purchasing.Suppliers UNION ALL SELECT * FROM Purchasing.Suppliers_Archive) AS s
        ON s.SupplierID = c.SupplierID
        AND s.ValidFrom <= c.ValidFrom
        AND (s.ValidTo > c.ValidFrom OR s.ValidTo IS NULL)
    INNER JOIN (SELECT * FROM Purchasing.SupplierCategories UNION ALL SELECT * FROM Purchasing.SupplierCategories_Archive) AS sc
        ON sc.SupplierCategoryID = s.SupplierCategoryID
        AND sc.ValidFrom <= c.ValidFrom
        AND (sc.ValidTo > c.ValidFrom OR sc.ValidTo IS NULL)
    INNER JOIN (SELECT * FROM Application.People UNION ALL SELECT * FROM Application.People_Archive) AS p
        ON p.PersonID = s.PrimaryContactPersonID
        AND p.ValidFrom <= c.ValidFrom
        AND (p.ValidTo > c.ValidFrom OR p.ValidTo IS NULL)
    """
    spark.sql(supplier_snapshot_sql)

    # ------------------------------------------------------------
    # Step 6: Create an index equivalent – Databricks Delta does not support
    #         traditional indexes, so we comment this out.
    # ------------------------------------------------------------
    # spark.sql("CREATE INDEX IX_SupplierChanges ON Integration.SupplierChanges_Temp (WWI_Supplier_ID, Valid_From)")

    # ------------------------------------------------------------
    # Step 7: Compute the correct Valid_To for each row.
    #         We use a window function to find the next Valid_From for the same supplier.
    # ------------------------------------------------------------
    compute_valid_to_sql = """
    CREATE OR REPLACE TEMP VIEW SupplierChanges_WithValidTo AS
    SELECT
        WWI_Supplier_ID,
        Supplier,
        Category,
        Primary_Contact,
        Supplier_Reference,
        Payment_Days,
        Postal_Code,
        Valid_From,
        COALESCE(
            (SELECT MIN(n.Valid_From) FROM Integration.SupplierChanges_Temp AS n
             WHERE n.WWI_Supplier_ID = t.WWI_Supplier_ID AND n.Valid_From > t.Valid_From),
            timestamp('{END_OF_TIME}')
        ) AS Valid_To_Calc
    FROM Integration.SupplierChanges_Temp AS t
    """
    # Inject the END_OF_TIME constant into the query
    spark.sql(compute_valid_to_sql.replace("{END_OF_TIME}", END_OF_TIME))

    # ------------------------------------------------------------
    # Step 8: Overwrite the temp table with the corrected Valid_To values.
    # ------------------------------------------------------------
    spark.sql("""
    INSERT OVERWRITE TABLE Integration.SupplierChanges_Temp
    SELECT
        WWI_Supplier_ID,
        Supplier,
        Category,
        Primary_Contact,
        Supplier_Reference,
        Payment_Days,
        Postal_Code,
        Valid_From,
        Valid_To_Calc AS Valid_To
    FROM SupplierChanges_WithValidTo
    """)

    # ------------------------------------------------------------
    # Step 9: Final result – order by Valid_From
    # ------------------------------------------------------------
    final_df = spark.sql("""
    SELECT
        WWI_Supplier_ID,
        Supplier,
        Category,
        Primary_Contact,
        Supplier_Reference,
        Payment_Days,
        Postal_Code,
        Valid_From,
        Valid_To
    FROM Integration.SupplierChanges_Temp
    ORDER BY Valid_From
    """)

    display(final_df.toDF(*[c.replace("_", " ") for c in final_df.columns]))

finally:
    # ------------------------------------------------------------
    # Cleanup: Drop the temporary Delta table used as #SupplierChanges
    # ------------------------------------------------------------
    spark.sql("DROP TABLE IF EXISTS Integration.SupplierChanges_Temp")