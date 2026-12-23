# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: define widgets to capture input parameters for the procedure
# ------------------------------------------------------------
dbutils.widgets.text("LastCutoff", "", "LastCutoff (datetime string, e.g., 2023-01-01 00:00:00)")
dbutils.widgets.text("NewCutoff", "", "NewCutoff (datetime string, e.g., 2023-02-01 00:00:00)")

# COMMAND ----------
# ------------------------------------------------------------
# Retrieve and validate parameters
# ------------------------------------------------------------
last_cutoff_str = dbutils.widgets.get("LastCutoff")
new_cutoff_str  = dbutils.widgets.get("NewCutoff")

# COMMAND ----------
if not last_cutoff_str or not new_cutoff_str:
    print("Both LastCutoff and NewCutoff must be provided.")
    dbutils.notebook.exit("Missing parameters")

# COMMAND ----------
# ------------------------------------------------------------
# Build the combined query (UNION ALL) that mirrors the original
# stored procedure logic. The query uses Spark SQL syntax:
# - Backticks for identifiers that contain spaces or special characters
# - CAST for data type conversion
# - COALESCE for null handling
# - DATE truncation via CAST(... AS date)
# - CAST string literals to TIMESTAMP instead of TIMESTAMP typed literals
# ------------------------------------------------------------
combined_query = f'''
SELECT
    CAST(ct.TransactionDate AS DATE)               AS `Date Key`,
    ct.CustomerTransactionID                      AS `WWI Customer Transaction ID`,
    CAST(NULL AS INT)                              AS `WWI Supplier Transaction ID`,
    ct.InvoiceID                                   AS `WWI Invoice ID`,
    CAST(NULL AS INT)                              AS `WWI Purchase Order ID`,
    CAST(NULL AS STRING)                           AS `Supplier Invoice Number`,
    ct.AmountExcludingTax                          AS `Total Excluding Tax`,
    ct.TaxAmount                                   AS `Tax Amount`,
    ct.TransactionAmount                           AS `Total Including Tax`,
    ct.OutstandingBalance                          AS `Outstanding Balance`,
    ct.IsFinalized                                 AS `Is Finalized`,
    COALESCE(i.CustomerID, ct.CustomerID)          AS `WWI Customer ID`,
    ct.CustomerID                                  AS `WWI Bill To Customer ID`,
    CAST(NULL AS INT)                              AS `WWI Supplier ID`,
    ct.TransactionTypeID                           AS `WWI Transaction Type ID`,
    ct.PaymentMethodID                             AS `WWI Payment Method ID`,
    ct.LastEditedWhen                              AS `Last Modified When`
FROM `Sales`.`CustomerTransactions` AS ct
LEFT JOIN `Sales`.`Invoices` AS i
  ON ct.InvoiceID = i.InvoiceID
WHERE ct.LastEditedWhen > CAST('{last_cutoff_str}' AS TIMESTAMP)
  AND ct.LastEditedWhen <= CAST('{new_cutoff_str}' AS TIMESTAMP)

UNION ALL

SELECT
    CAST(st.TransactionDate AS DATE)               AS `Date Key`,
    CAST(NULL AS INT)                              AS `WWI Customer Transaction ID`,
    st.SupplierTransactionID                       AS `WWI Supplier Transaction ID`,
    CAST(NULL AS INT)                              AS `WWI Invoice ID`,
    st.PurchaseOrderID                             AS `WWI Purchase Order ID`,
    st.SupplierInvoiceNumber                       AS `Supplier Invoice Number`,
    st.AmountExcludingTax                          AS `Total Excluding Tax`,
    st.TaxAmount                                   AS `Tax Amount`,
    st.TransactionAmount                           AS `Total Including Tax`,
    st.OutstandingBalance                          AS `Outstanding Balance`,
    st.IsFinalized                                 AS `Is Finalized`,
    CAST(NULL AS INT)                              AS `WWI Customer ID`,
    CAST(NULL AS INT)                              AS `WWI Bill To Customer ID`,
    st.SupplierID                                  AS `WWI Supplier ID`,
    st.TransactionTypeID                           AS `WWI Transaction Type ID`,
    st.PaymentMethodID                             AS `WWI Payment Method ID`,
    st.LastEditedWhen                              AS `Last Modified When`
FROM `Purchasing`.`SupplierTransactions` AS st
WHERE st.LastEditedWhen > CAST('{last_cutoff_str}' AS TIMESTAMP)
  AND st.LastEditedWhen <= CAST('{new_cutoff_str}' AS TIMESTAMP)
'''

# COMMAND ----------
# ------------------------------------------------------------
# Execute the query and collect results
# ------------------------------------------------------------
result_df = spark.sql(combined_query)

# COMMAND ----------
# ------------------------------------------------------------
# Display the result set (equivalent to the SELECT in the procedure)
# ------------------------------------------------------------
display(result_df)
