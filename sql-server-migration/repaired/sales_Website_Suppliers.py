# Databricks notebook source
# COMMAND ----------
# Import required modules (Databricks provides SparkSession by default)
import sys

# COMMAND ----------
# ------------------------------------------------------------
# Create or replace the view `Website.Suppliers` in Databricks.
# The original T‑SQL view uses square brackets for schema naming;
# they are replaced with dot notation and backticks are omitted
# because the identifiers contain no spaces or special characters.
# ------------------------------------------------------------
spark.sql("""
CREATE OR REPLACE VIEW Website.Suppliers AS
SELECT
    s.SupplierID,
    s.SupplierName,
    sc.SupplierCategoryName,
    pp.FullName AS PrimaryContact,
    ap.FullName AS AlternateContact,
    s.PhoneNumber,
    s.FaxNumber,
    s.WebsiteURL,
    dm.DeliveryMethodName AS DeliveryMethod,
    c.CityName AS CityName,
    s.DeliveryLocation,
    s.SupplierReference
FROM Purchasing.Suppliers AS s
LEFT OUTER JOIN Purchasing.SupplierCategories AS sc
    ON s.SupplierCategoryID = sc.SupplierCategoryID
LEFT OUTER JOIN Application.People AS pp
    ON s.PrimaryContactPersonID = pp.PersonID
LEFT OUTER JOIN Application.People AS ap
    ON s.AlternateContactPersonID = ap.PersonID
LEFT OUTER JOIN Application.DeliveryMethods AS dm
    ON s.DeliveryMethodID = dm.DeliveryMethodID
LEFT OUTER JOIN Application.Cities AS c
    ON s.DeliveryCityID = c.CityID
""")