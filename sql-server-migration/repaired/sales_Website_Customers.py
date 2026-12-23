# Databricks notebook source
# COMMAND ----------
# ----------------------------------------------------------------------
# Create the view `Website.Customers` by translating the T‑SQL definition
# to a Spark SQL `CREATE OR REPLACE VIEW`.  All identifiers are expressed
# using backticks where necessary (e.g., when a name contains a dot or
# reserved word).  Databricks provides the `spark` session automatically.
# ----------------------------------------------------------------------
spark.sql("""
CREATE OR REPLACE VIEW `Website`.`Customers` AS
SELECT
    s.CustomerID,
    s.CustomerName,
    sc.CustomerCategoryName,
    pp.FullName               AS PrimaryContact,
    ap.FullName               AS AlternateContact,
    s.PhoneNumber,
    s.FaxNumber,
    bg.BuyingGroupName,
    s.WebsiteURL,
    dm.DeliveryMethodName    AS DeliveryMethod,
    c.CityName               AS CityName,
    s.DeliveryLocation,
    s.DeliveryRun,
    s.RunPosition
FROM `Sales`.`Customers`           AS s
LEFT OUTER JOIN `Sales`.`CustomerCategories` AS sc
    ON s.CustomerCategoryID = sc.CustomerCategoryID
LEFT OUTER JOIN `Application`.`People` AS pp
    ON s.PrimaryContactPersonID = pp.PersonID
LEFT OUTER JOIN `Application`.`People` AS ap
    ON s.AlternateContactPersonID = ap.PersonID
LEFT OUTER JOIN `Sales`.`BuyingGroups` AS bg
    ON s.BuyingGroupID = bg.BuyingGroupID
LEFT OUTER JOIN `Application`.`DeliveryMethods` AS dm
    ON s.DeliveryMethodID = dm.DeliveryMethodID
LEFT OUTER JOIN `Application`.`Cities` AS c
    ON s.DeliveryCityID = c.CityID
""")  # End of view creation

# COMMAND ----------
# ----------------------------------------------------------------------
# (Optional) Verify that the view was created successfully by listing it.
# ----------------------------------------------------------------------
display(spark.sql("SHOW VIEWS IN `Website`"))