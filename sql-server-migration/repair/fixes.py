"""Every change made to the converted programs, in the order it is applied.

Each entry is (program, kind, old text, new text, why). kind is "small" when the original leaves only one right
answer, and "decision" when two sensible owners could choose differently. The old text must be in the converted
program, so a change can't silently miss.
"""
import re

FIXES, RULES = [], []


def fix(name, kind, old, new, why):
    FIXES.append((name, kind, old, new, why))


def between(name, kind, start, end, new, why):
    """Replace everything from start up to (not including) end."""
    FIXES.append((name, kind, (start, end), new, why))


HISTORY = "(SELECT * FROM {0} UNION ALL SELECT * FROM {0}_Archive)"
AS_OF = "\n    AND {0}.ValidFrom <= {1} AND {0}.ValidTo > {1}"
FLAGS = "IsEmployee|IsSalesperson|IsChillerStock|IsPermittedToLogon|IsCompressed"


def rename_tables(code):
    for t in ("ETL Cutoff", "Stock Item", "Stock Holding", "Payment Method", "Transaction Type"):
        code = re.sub(rf"(Integration|Dimension|Fact)(`?\.`?){t}`", lambda m: f"{m[1]}{m[2].rstrip('`')}{t.replace(' ', '_')}" + ("" if m[2].endswith("`") else "`"), code)
        code = re.sub(rf"(Integration|Dimension|Fact)\.{t}\b", lambda m: f"{m[1]}.{t.replace(' ', '_')}", code)
    return code


def yes_no(code):
    code = re.sub(rf"\b((?:\w+\.)?(?:{FLAGS})) = 0\b", r"\1 = false", code)
    return re.sub(rf"\b((?:\w+\.)?(?:{FLAGS})) (?:<>|!=) 0\b", r"\1 = true", code)


RULES += [
    (rename_tables, "small", "Table names with a space were loaded with an underscore"),
    (yes_no, "small", "Yes/no columns are BOOLEAN, so they can't be compared with 0"),
    (lambda c: c.replace(".rdd.isEmpty()", ".isEmpty()"), "small", "RDD calls aren't available on serverless compute"),
    (lambda c: re.sub(r"`\{(tbl|table_name)\}`", r"{\1}", c), "small", "With backticks around schema and table together, the undo step looked for a table that doesn't exist and did nothing"),
]
MAPPED = "TBLPROPERTIES ('delta.columnMapping.mode' = 'name')"
SPACES = "A Delta table needs column mapping before its column names can hold spaces"
PAST = "Read the history the original kept in its archive tables"

# --- Reading changed rows for the reporting database ---
N = "sales_Integration_GetPaymentMethodUpdates"
fix(N, "small", "`Valid To` TIMESTAMP\n    )\n", f"`Valid To` TIMESTAMP\n    ) {MAPPED}\n", SPACES)
fix(N, "decision", 'spark.table("Application.PaymentMethods")', 'spark.table("Application.PaymentMethods").unionByName(spark.table("Application.PaymentMethods_Archive"))', PAST)

N = "sales_Integration_GetTransactionTypeUpdates"
fix(N, "small", 'END_OF_TIME = "9999', 'from pyspark.sql import Window, functions as F\n\nEND_OF_TIME = "9999', "The converted program used F and Window without importing them")
fix(N, "small", "`Valid To` TIMESTAMP\n)\n", f"`Valid To` TIMESTAMP\n) {MAPPED}\n", SPACES)
fix(N, "decision", "LEFT JOIN Application.TransactionTypes tt\n  ON tt.TransactionTypeID = cp.TransactionTypeID", f"JOIN {HISTORY.format('Application.TransactionTypes')} tt\n  ON tt.TransactionTypeID = cp.TransactionTypeID" + AS_OF.format("tt", "cp.ValidFrom"), PAST)

N = "sales_Integration_GetStockItemUpdates"
fix(N, "small", "`Valid To` TIMESTAMP\n)\n", f"`Valid To` TIMESTAMP\n) {MAPPED}\n", SPACES)
fix(N, "decision", "CAST(NULL AS DECIMAL(18,3))  AS `Tax Rate`,   -- placeholder; adjust if a real tax column exists", "si.LeadTimeDays              AS `Tax Rate`,   -- the original really does this; si.TaxRate looks like what was meant", "Keep the original's rule until its owner decides")
fix(N, "decision", "JOIN Warehouse.StockItems AS si", f"JOIN {HISTORY.format('Warehouse.StockItems')} AS si", PAST)
for t, a, on in (("PackageTypes", "spt", "si.UnitPackageID = spt.PackageTypeID"), ("PackageTypes", "bpt", "si.OuterPackageID = bpt.PackageTypeID"), ("Colors", "c", "si.ColorID = c.ColorID")):
    fix(N, "decision", f"JOIN Warehouse.{t} AS {a}\n    ON {on}", f"JOIN {HISTORY.format('Warehouse.' + t)} AS {a}\n    ON {on}" + AS_OF.format(a, "si.ValidFrom"), PAST)
fix(N, "small", '"`Valid To`",\n        F.coalesce', '"Valid To",\n        F.coalesce', "withColumn takes the plain name, so the backticks made a second column")

N = "sales_Integration_GetPurchaseUpdates"
for c in ("Ordered", "Received"):
    fix(N, "small", f"`{c} Outs`", f"`{c} Outers`", "Two columns came back with a shortened name, and the next program in the chain asks for the full one")

N = "sales_Integration_GetEmployeeUpdates"
fix(N, "small", '(F.col("IsEmployee") != 0)', 'F.col("IsEmployee")', "Yes/no columns are BOOLEAN, so they can't be compared with 0")
fix(N, "small", 'employee_changes_df.write.format("delta").mode("overwrite").saveAsTable("Integration.EmployeeChanges")', 'employee_changes_df.createOrReplaceTempView("EmployeeChangesFinal")', "The second write changed the column names of the table it was reading; a view does the same job")
fix(N, "small", '.withColumnRenamed("ValidFrom", "Valid_From")', '.withColumnRenamed("ValidFrom", "Valid From")', "The last step asks for the original column names")
fix(N, "small", '"Valid_To",', '"Valid To",', "The last step asks for the original column names")
fix(N, "small", "FROM Integration.EmployeeChanges\n    ORDER", "FROM EmployeeChangesFinal\n    ORDER", "Read the view")
fix(N, "small", '.orderBy("ValidFrom")\n', '.orderBy(F.expr("unix_micros(ValidFrom)")).rangeBetween(1, Window.unboundedFollowing)\n', "The next row must start later; LEAD also returns a row with the same start")
fix(N, "small", 'F.lead("ValidFrom").over(emp_window)', 'F.min("ValidFrom").over(emp_window)', "Same as above")

N = "sales_Integration_GetSupplierUpdates"
fix(N, "small", """ON s.SupplierID = (
            SELECT SupplierID
            FROM Purchasing.Suppliers AS s2
            WHERE s2.SupplierID = s.SupplierID
              AND s2.ValidFrom <= c.ValidFrom
              AND (s2.ValidTo > c.ValidFrom OR s2.ValidTo IS NULL)
            ORDER BY s2.ValidFrom DESC
            LIMIT 1
        )""", "ON s.SupplierCategoryID = c.SupplierCategoryID\n        AND s.ValidFrom <= c.ValidFrom\n        AND s.ValidTo > c.ValidFrom", "Spark doesn't allow this subquery in a join, and it left out the category")
fix(N, "small", "c.ValidFrom                AS Valid_From", "s.ValidFrom                AS Valid_From", "The original keeps the supplier's own start date")
fix(N, "decision", re.compile(r"JOIN ((?:Purchasing|Application)\.\w+) AS"), lambda m: f"JOIN {HISTORY.format(m[1])} AS", PAST)
fix(N, "small", "LEAD(Valid_From) OVER (PARTITION BY WWI_Supplier_ID ORDER BY Valid_From),", "(SELECT MIN(n.Valid_From) FROM Integration.SupplierChanges_Temp AS n\n             WHERE n.WWI_Supplier_ID = t.WWI_Supplier_ID AND n.Valid_From > t.Valid_From),", "The next row must start later; LEAD also returns a row with the same start")
fix(N, "small", "display(final_df)", 'display(final_df.toDF(*[c.replace("_", " ") for c in final_df.columns]))', "Return the column names of the original")
fix(N, "small", "AS Valid_To_Calc\n    FROM Integration.SupplierChanges_Temp", "AS Valid_To_Calc\n    FROM Integration.SupplierChanges_Temp AS t", "Name the table for the line above")

N = "sales_Integration_GetCustomerUpdates"
fix(N, "small", "`Valid To` TIMESTAMP\n) USING DELTA", f"`Valid To` TIMESTAMP\n) USING DELTA {MAPPED}", SPACES)
fix(N, "decision", re.compile(r"JOIN ((?:Sales\.|`Application`\.)\w+) AS"), lambda m: f"JOIN {HISTORY.format(m[1])} AS", PAST)
fix(N, "small", "    cc.*,\n    LEAD", "    cc.`WWI Customer ID`, cc.`Valid From`,\n    LEAD", "Match each row on its own start date, not only on the customer")
fix(N, "small", "FROM CustomerChanges cc\n", "FROM (SELECT DISTINCT `WWI Customer ID`, `Valid From` FROM CustomerChanges) cc\n", "The next row must start later; LEAD also returns a row with the same start")
fix(N, "small", "        `WWI Customer ID`,\n        CASE\n            WHEN next", "        `WWI Customer ID`,\n        `Valid From`,\n        CASE\n            WHEN next", "Match each row on its own start date, not only on the customer")
fix(N, "small", "THEN date_sub(next_valid_from, 1)   -- one day before next change", "THEN next_valid_from", "The original ends a row when the next one starts, not a day before")
fix(N, "small", "ON target.`WWI Customer ID` = src.`WWI Customer ID`\n", "ON target.`WWI Customer ID` = src.`WWI Customer ID` AND target.`Valid From` = src.`Valid From`\n", "Match each row on its own start date, not only on the customer")

N = "sales_Integration_GetCityUpdates"
fix(N, "small", "`Valid To` TIMESTAMP\n)\n", f"`Valid To` TIMESTAMP\n) {MAPPED}\n", SPACES)
between(N, "decision", "# ------------------------------------------------------------\n# Function to capture", "# ------------------------------------------------------------\n# Compute the `Valid To`", f'''# ------------------------------------------------------------
# For each change, take the city as it was at that moment, from the current and the archive tables.
# ------------------------------------------------------------
for changes, match in ((country_changes_df, "co.CountryID"), (stateprov_changes_df, "sp.StateProvinceID"), (city_changes_df, "c.CityID")):
    changes.createOrReplaceTempView("changes")
    spark.sql(f"""
        INSERT INTO Integration_CityChanges
        SELECT c.CityID, c.CityName, sp.StateProvinceName, co.CountryName, co.Continent, sp.SalesTerritory, co.Region, co.Subregion,
               ST_ASTEXT(c.Location), COALESCE(c.LatestRecordedPopulation, 0), e.ValidFrom, NULL
        FROM changes AS e
        CROSS JOIN {HISTORY.format("Application.Cities")} AS c
        JOIN {HISTORY.format("Application.StateProvinces")} AS sp ON c.StateProvinceID = sp.StateProvinceID
        JOIN {HISTORY.format("Application.Countries")} AS co ON sp.CountryID = co.CountryID
        WHERE {{match}} = e.EntityID
          AND c.ValidFrom <= e.ValidFrom AND c.ValidTo > e.ValidFrom
          AND sp.ValidFrom <= e.ValidFrom AND sp.ValidTo > e.ValidFrom
          AND co.ValidFrom <= e.ValidFrom AND co.ValidTo > e.ValidFrom
    """)

# COMMAND ----------
''', "Delta's own version history starts on the day the table was loaded, so the older history has to come from the archive tables. One pass also replaces one query per changed row")
between(N, "small", "city_changes_df = spark.table(", "# ------------------------------------------------------------\n# Final result set", '''spark.sql("""
CREATE OR REPLACE TEMP VIEW city_with_valid_to AS
SELECT c.* EXCEPT (`Valid To`), COALESCE(n.next_from, TIMESTAMP'9999-12-31 23:59:59.999999') AS `Valid To`
FROM Integration_CityChanges AS c
JOIN (SELECT `WWI City ID`, `Valid From`, LEAD(`Valid From`) OVER (PARTITION BY `WWI City ID` ORDER BY `Valid From`) AS next_from
      FROM (SELECT DISTINCT `WWI City ID`, `Valid From` FROM Integration_CityChanges)) AS n
  ON n.`WWI City ID` = c.`WWI City ID` AND n.`Valid From` = c.`Valid From`
""")

# COMMAND ----------
''', "withColumn takes the plain name, so the backticks made a second column; and the next row must start later")
fix(N, "small", "FROM Integration_CityChanges\nORDER BY", "FROM city_with_valid_to\nORDER BY", "Read the view")
fix(N, "small", "    `Location`,\n    `Latest Recorded Population`,\n    `Valid From`,\n    `Valid To`\nFROM city_with_valid_to", "    `Location` AS geography,\n    `Latest Recorded Population`,\n    `Valid From`,\n    `Valid To`\nFROM city_with_valid_to", "The original really returns this column as geography, because of a missing comma. Keep the name that others may rely on")

N = "sales_Integration_GetSaleUpdates"
fix(N, "small", "AS `WWI Salesperson ID`", "AS `WWI Saleperson ID`", "The original misspells this column, and the converter corrected it. Keep the name that others may rely on")

# --- The calendar ---
N = "reporting_Integration_GenerateDateDimensionColumns"
fix(N, "small", 'F.date_format(F.col("Date"), "EEEE").alias("Day")', 'F.dayofmonth(F.col("Date")).cast("string").alias("Day")', "In the original, DATENAME(day) is the day of the month as text, not the weekday")
fix(N, "small", "# Full day name (e.g., Monday). Spark uses 'EEEE' pattern.", "# The day of the month as text, like DATENAME(day, ...)", "Comment for the line below")

N = "reporting_Integration_PopulateDateDimensionForYear"
fix(N, "small", 'str(F.year(F.current_date()).cast("int"))', 'spark.sql("SELECT string(year(current_date()))").first()[0]', "The default was a column expression instead of a year")
between(N, "small", 'start_date = F.make_date', "# -------------------------------------------------------------------------\n# Insert only missing", '''enriched_df = spark.sql(f"""
    SELECT d AS `Date`, day(d) AS `Day Number`, string(day(d)) AS `Day`, date_format(d, 'MMMM') AS `Month`, date_format(d, 'MMM') AS `Short Month`,
           month(d) AS `Calendar Month Number`, 'CY' || year(d) || '-' || date_format(d, 'MMM') AS `Calendar Month Label`,
           year(d) AS `Calendar Year`, 'CY' || year(d) AS `Calendar Year Label`,
           IF(month(d) > 10, month(d) - 10, month(d) + 2) AS `Fiscal Month Number`, 'FY' || fy || '-' || date_format(d, 'MMM') AS `Fiscal Month Label`,
           fy AS `Fiscal Year`, 'FY' || fy AS `Fiscal Year Label`, weekofyear(d) AS `ISO Week Number`
    FROM (SELECT d, year(d) + IF(month(d) > 10, 1, 0) AS fy
          FROM (SELECT explode(sequence(make_date({year_number}, 1, 1), make_date({year_number}, 12, 31))) AS d))
""")

# COMMAND ----------
''', "The converted program couldn't build the list of dates, and its fallback dropped the November start of the fiscal year")

# --- Passwords ---
UTF16 = "SQL Server hashes this text as UTF-16, and stores the bytes, not their hex text"
N = "sales_Website_ActivateWebsiteLogon"
fix(N, "small", "sha2(concat('{initial_password}', FullName), 256)", "unhex(sha2(encode(concat('{initial_password}', FullName), 'UTF-16LE'), 256))", UTF16)
fix(N, "small", '''    spark.sql(f"""
        UPDATE''', '''    rows_updated = spark.sql(f"""
        UPDATE''', "Count the rows that this update changed; the converted check also passed for a person who was already active")
between(N, "small", "    # Verify that a row", "    if rows_updated == 0:", "    # The update returns the number of rows it changed.\n", "Same as above")
fix(N, "small", '''AND IsPermittedToLogon = false
    """)''', '''AND IsPermittedToLogon = false
    """).first()[0]''', "Same as above")
fix(N, "small", "    dbutils.notebook.exit(str(err))", "    raise", "A failed activation must end as a failure")
N = "sales_Website_ChangePassword"
for w in ("old", "new"):
    fix(N, "small", f"sha2(concat('{{{w}_password}}', FullName), 256)", f"unhex(sha2(encode(concat('{{{w}_password}}', FullName), 'UTF-16LE'), 256))", UTF16)

# --- Prices and orders ---
N = "sales_Website_CalculateCustomerPrice"
MONEY = "Money stays in exact decimals; mixing in floats stopped the program"
fix(N, "small", 'float(unit_price_row[0]["UnitPrice"])', 'unit_price_row[0]["UnitPrice"]', MONEY)
fix(N, "small", "float(lowest_unit_price)", "lowest_unit_price", MONEY)
fix(N, "small", "float(highest_discount_amount)", "highest_discount_amount", MONEY)
fix(N, "small", "round(unit_price * highest_discount_pct / 100.0, 2)", 'calculated_price.__class__(unit_price * highest_discount_pct / 100).quantize(calculated_price.__class__("0.01"), rounding="ROUND_HALF_UP")', MONEY)
for v in ("buying_group_id", "customer_category_id"):
    c = {"buying_group_id": "BuyingGroupID", "customer_category_id": "CustomerCategoryID"}[v]
    fix(N, "small", f'{v} = cust_info[0]["{c}"]', f'{v} = "NULL" if cust_info[0]["{c}"] is None else cust_info[0]["{c}"]', "A customer without a buying group became the word None in the query")

N = "sales_Website_InsertCustomerOrders"
NUMBERS = "Continue the numbers from the highest one in use; an identity column is the other choice"
fix(N, "decision", 'spark.sql("""\nCREATE OR REPLACE TEMP VIEW OrdersToGenerate', 'last_order = spark.sql("SELECT COALESCE(MAX(OrderID), 0) FROM Sales.Orders").first()[0]\nspark.sql(f"""\nCREATE OR REPLACE TEMP VIEW OrdersToGenerate', NUMBERS)
fix(N, "decision", "NEXT VALUE FOR `Sequences.OrderID` AS OrderID", "{last_order} + ROW_NUMBER() OVER (ORDER BY o.OrderReference) AS OrderID", NUMBERS)
fix(N, "small", "ol.StockItemID, current_timestamp()) AS UnitPrice", "ol.StockItemID, current_date()) AS UnitPrice", "The price function takes a date. It's now a Unity Catalog function, so every program and report shares one pricing rule")

N = "sales_Website_InvoiceCustomerOrders"
fix(N, "small", "        WHERE itg.OrderID IS NULL\n", """        LEFT JOIN Sales.Orders o ON oti.OrderID = o.OrderID
        LEFT JOIN Sales.Invoices i ON oti.OrderID = i.OrderID
        WHERE itg.OrderID IS NULL OR o.PickingCompletedWhen IS NULL OR i.InvoiceID IS NOT NULL
""", "The original also refuses orders that aren't picked or already have an invoice; this check was lost")
fix(N, "small", "INSERT INTO Sales.Invoices\n", """INSERT INTO Sales.Invoices
            (InvoiceID, CustomerID, BillToCustomerID, OrderID, DeliveryMethodID, ContactPersonID, AccountsPersonID, SalespersonPersonID,
             PackedByPersonID, InvoiceDate, CustomerPurchaseOrderNumber, IsCreditNote, CreditNoteReason, Comments, DeliveryInstructions,
             InternalComments, TotalDryItems, TotalChillerItems, DeliveryRun, RunPosition, ReturnedDeliveryData, LastEditedBy, LastEditedWhen)
""", "Name the columns; the converted inserts relied on their order")
fix(N, "small", "0                                   AS IsCreditNote", "false                               AS IsCreditNote", "Yes/no columns are BOOLEAN")
fix(N, "small", "concat_ws(', ', c.DeliveryAddressLine1, c.DeliveryAddressLine2)", "c.DeliveryAddressLine1 || ', ' || c.DeliveryAddressLine2", "Same result as the original when an address line is empty")
fix(N, "small", "NULL                                AS ReturnedDeliveryData", """'{{"Events":[{{"Event":"Ready for collection","EventTime":"' || date_format(current_timestamp(), "yyyy-MM-dd'T'HH:mm:ss")
                || '","ConNote":"EAN-125-' || (itg.InvoiceID + 1050) || '"}}]}}' AS ReturnedDeliveryData""", "The first delivery event was left out")
fix(N, "small", "INSERT INTO Sales.InvoiceLines\n        SELECT\n", """INSERT INTO Sales.InvoiceLines
            (InvoiceID, StockItemID, Description, PackageTypeID, Quantity, UnitPrice, TaxRate, TaxAmount, LineProfit,
             ExtendedPrice, LastEditedBy, LastEditedWhen)
        SELECT
""", "Name the columns; the converted inserts relied on their order and missed the numbered key")
fix(N, "small", "INSERT INTO Warehouse.StockItemTransactions\n        SELECT\n", """INSERT INTO Warehouse.StockItemTransactions
            (StockItemID, TransactionTypeID, CustomerID, InvoiceID, SupplierID, PurchaseOrderID,
             TransactionOccurredWhen, Quantity, LastEditedBy, LastEditedWhen)
        SELECT
""", "Name the columns; the converted inserts relied on their order and missed the numbered key")
fix(N, "small", "INSERT INTO Sales.CustomerTransactions\n        SELECT\n", """INSERT INTO Sales.CustomerTransactions
            (CustomerID, TransactionTypeID, InvoiceID, PaymentMethodID, TransactionDate, AmountExcludingTax, TaxAmount,
             TransactionAmount, OutstandingBalance, FinalizationDate, LastEditedBy, LastEditedWhen)
        SELECT
""", "Name the columns; the converted inserts relied on their order and missed the numbered key")
fix(N, "small", "NULL                                                    AS OutstandingBalance", "(subtotal.ExcludingTax + subtotal.TaxAmount)            AS OutstandingBalance", "A new invoice is still to be paid in full; the converted program left the balance empty")
fix(N, "small", "CROSS JOIN (\n            SELECT\n                SUM(il.ExtendedPrice", "CROSS JOIN LATERAL (\n            SELECT\n                SUM(il.ExtendedPrice", "The subquery uses the invoice number, so it needs LATERAL")
fix(N, "decision", "seq_start = seq_start_row", "# " + NUMBERS + ".\nseq_start = seq_start_row", NUMBERS)

# --- Sensors ---
N = "sales_Website_RecordColdRoomTemperatures"
fix(N, "small", "        FROM {sensor_readings_tbl}\n    ) AS source", "        FROM {sensor_readings_tbl}\n        QUALIFY ROW_NUMBER() OVER (PARTITION BY ColdRoomSensorNumber ORDER BY SensorDataListID DESC) = 1\n    ) AS source", "A sensor can send several readings at once; the last one counts. The original warns about this in a comment")
fix(N, "decision", "    # MERGE statement to apply", '''    # SQL Server kept every replaced reading by itself. Here the program saves them in the archive table.
    spark.sql(f"""
    INSERT INTO {target_table}_Archive (ColdRoomTemperatureID, ColdRoomSensorNumber, RecordedWhen, Temperature, ValidFrom, ValidTo)
    SELECT ColdRoomTemperatureID, ColdRoomSensorNumber, RecordedWhen, Temperature, ValidFrom, current_timestamp()
    FROM {target_table} WHERE ColdRoomSensorNumber IN (SELECT ColdRoomSensorNumber FROM {sensor_readings_tbl})
    UNION ALL
    SELECT t.ColdRoomTemperatureID, r.ColdRoomSensorNumber, r.RecordedWhen, r.Temperature, current_timestamp(), current_timestamp()
    FROM {sensor_readings_tbl} AS r LEFT JOIN {target_table} AS t ON t.ColdRoomSensorNumber = r.ColdRoomSensorNumber
    QUALIFY ROW_NUMBER() OVER (PARTITION BY r.ColdRoomSensorNumber ORDER BY r.SensorDataListID DESC) > 1
    """)

    # MERGE statement to apply''', "Keep the history of readings that SQL Server kept by itself")
fix(N, "small", "target.Temperature   = source.Temperature\n", "target.Temperature   = source.Temperature,\n            target.ValidFrom     = current_timestamp()\n", "The new reading is valid from now")
fix(N, "small", "INSERT (ColdRoomSensorNumber, RecordedWhen, Temperature)\n        VALUES (source.ColdRoomSensorNumber, source.RecordedWhen, source.Temperature)", "INSERT (ColdRoomSensorNumber, RecordedWhen, Temperature, ValidFrom, ValidTo)\n        VALUES (source.ColdRoomSensorNumber, source.RecordedWhen, source.Temperature, current_timestamp(), TIMESTAMP'9999-12-31 23:59:59.999999')", "Fill the dates that SQL Server filled by itself")
fix(N, "small", 'dbutils.notebook.exit("Procedure failed.")', "raise", "A failed load must end as a failure")

N = "sales_Website_RecordVehicleTemperature"
fix(N, "small", '"struct<Recordings:array<struct>>"', '"struct<Recordings:array<string>>"', "The description of the JSON wasn't valid")
fix(N, "small", "sensor_json_df = spark.read.json(spark.sparkContext.parallelize([full_sensor_data_json]))", '''import json
    text, readings = full_sensor_data_json, []
    at = text.index("[", text.index('"Recordings"')) + 1
    for _ in json.loads(text)["Recordings"]:
        start = text.index("{", at)
        at = json.JSONDecoder().raw_decode(text, start)[1]
        readings.append(text[start:at])
    sensor_json_df = spark.createDataFrame([(readings,)], "Recordings array<string>")''', "sparkContext isn't available on serverless compute. Cutting each reading out of the text also keeps it exactly as it arrived")
for c in ("rego", "sensor", "when", "temp"):
    fix(N, "small", f'F.col("rec.properties.{c}")', f'F.get_json_object("rec", "$.properties.{c}")', "Read the field from the original text")
fix(N, "small", 'F.to_json(F.col("rec"))', 'F.col("rec")', "Keep the sensor's message exactly as it arrived")
fix(N, "small", 'F.lit(0).cast("int").alias("IsCompressed")', 'F.lit(False).alias("IsCompressed")', "Yes/no columns are BOOLEAN")
N = "sales_Website_VehicleTemperatures"
fix(N, "small", "# Create or replace the view", '''# SQL Server compresses with gzip and stores this text as UTF-16.
spark.sql("""
CREATE OR REPLACE FUNCTION Website.Decompress(data BINARY) RETURNS STRING LANGUAGE PYTHON AS $$
import gzip
return None if data is None else gzip.decompress(bytes(data)).decode("utf-16-le")
$$
""")
# Create or replace the view''', "The converted view returned nothing for compressed readings. The sample has none, so only a separate check shows it")
between(N, "small", "                -- Replace `NULL`", "            ELSE vt.FullSensorData", "                Website.Decompress(vt.CompressedSensorData)\n", "Same as above")

# --- Searches ---
for n in ("Customers", "Suppliers"):
    fix(f"sales_Website_SearchFor{n}", "small", "LIKE concat('%'", "ILIKE concat('%'", "SQL Server ignores capitals here")
N = "sales_Website_SearchForPeople"
fix(N, "small", "LIKE concat('%', {spark._jvm.org.apache.commons.lang3.StringEscapeUtils.escapeSql(search_text)}, '%')", "ILIKE concat('%', :search_text, '%')", "Java calls aren't available on serverless compute; a query parameter is also the safe way to pass typed text. SQL Server ignores capitals here")
fix(N, "small", "result_df = spark.sql(query)", 'result_df = spark.sql(query, args={"search_text": search_text})', "Same as above")

# --- Loading the reporting database ---
def lookups(table, keys):
    """The original's key lookups: the first version of each record that was valid when the row last changed.

    The city list holds some cities twice with the same start date. SQL Server took the lower key, so this does too.
    """
    joins, picks, sets = [], [], []
    for i, (key, dim, dim_key, dim_id, row_id) in enumerate(keys):
        joins.append(f"        LEFT JOIN Dimension.{dim} AS d{i} ON d{i}.`{dim_id}` = s.`{row_id}` AND s.`Last Modified When` > d{i}.`Valid From` AND s.`Last Modified When` <= d{i}.`Valid To`")
        picks.append(f"            COALESCE(MIN_BY(d{i}.`{dim_key}`, STRUCT(d{i}.`Valid From`, d{i}.`{dim_key}`)), 0) AS k{i}")
        sets.append(f"target.`{key}` = src.k{i}")
    nl, comma = "\n", ",\n"
    return f'''    spark.sql("""
    MERGE INTO Integration.{table}_Staging AS target
    USING (
        SELECT s.`{table} Staging Key`,
{comma.join(picks)}
        FROM Integration.{table}_Staging AS s
{nl.join(joins)}
        GROUP BY s.`{table} Staging Key`
    ) AS src
    ON target.`{table} Staging Key` = src.`{table} Staging Key`
    WHEN MATCHED THEN UPDATE SET
        {(comma + "        ").join(sets)}
    """)

    '''


CUSTOMER = ("Customer", "Customer Key", "WWI Customer ID")
ONE_ROW = "One order has several rows, so match each row on its own key"
N = "reporting_Integration_MigrateStagedSaleData"
between(N, "small", "    # Example MERGE for City Key", "# ----------------------------------------------------------------\n    # 2) Delete", lookups("Sale", [
    ("City Key", "City", "City Key", "WWI City ID", "WWI City ID"), ("Customer Key", *CUSTOMER, "WWI Customer ID"),
    ("Bill To Customer Key", *CUSTOMER, "WWI Bill To Customer ID"), ("Stock Item Key", "Stock_Item", "Stock Item Key", "WWI Stock Item ID", "WWI Stock Item ID"),
    ("Salesperson Key", "Employee", "Employee Key", "WWI Employee ID", "WWI Salesperson ID")]),
    "Four of the five key lookups were left out, with the comment 'for brevity'")
N = "reporting_Integration_MigrateStagedTransactionData"
between(N, "small", '    spark.sql(f"""\n    MERGE INTO Integration.Transaction_Staging', "# ------------------------------------------------------------------\n    # 3B", lookups("Transaction", [
    ("Customer Key", *CUSTOMER, "WWI Customer ID"), ("Bill To Customer Key", *CUSTOMER, "WWI Bill To Customer ID"),
    ("Supplier Key", "Supplier", "Supplier Key", "WWI Supplier ID", "WWI Supplier ID"),
    ("Transaction Type Key", "Transaction_Type", "Transaction Type Key", "WWI Transaction Type ID", "WWI Transaction Type ID"),
    ("Payment Method Key", "Payment_Method", "Payment Method Key", "WWI Payment Method ID", "WWI Payment Method ID")]),
    "It matched on a column that doesn't exist, and looked only at the newest version of each record")
N = "reporting_Integration_MigrateStagedOrderData"
fix(N, "small", "            o.`WWI Order ID`,\n            COALESCE", "            o.`Order Staging Key`,\n            COALESCE", ONE_ROW)
fix(N, "small", "ON target.`WWI Order ID` = src.`WWI Order ID`", "ON target.`Order Staging Key` = src.`Order Staging Key`", ONE_ROW)
fix(N, "small", "`Valid From` DESC\n                LIMIT", "`Valid From`\n                LIMIT", "The original takes the first match, not the last")
N = "reporting_Integration_MigrateStagedPurchaseData"
fix(N, "small", "        p.`WWI Purchase Order ID`,\n", "        p.`Purchase Staging Key`,\n", ONE_ROW)
fix(N, "small", "ON target.`WWI Purchase Order ID` = src.`WWI Purchase Order ID`", "ON target.`Purchase Staging Key` = src.`Purchase Staging Key`", ONE_ROW)
N = "reporting_Integration_MigrateStagedMovementData"
fix(N, "small", "`Last Modified When`", "`Last Modifed When`", "The original column name is misspelled, and the converter corrected it")
N = "reporting_Integration_MigrateStagedCityData"
fix(N, "small", "INSERT INTO Dimension.City\n        SELECT", """INSERT INTO Dimension.City
            (`WWI City ID`, City, `State Province`, Country, Continent, `Sales Territory`, Region, Subregion, Location,
             `Latest Recorded Population`, `Valid From`, `Valid To`, `Lineage Key`)
        SELECT""", "Name the columns, so that the table fills its numbered key")
N = "reporting_Integration_MigrateStagedStockHoldingData"
fix(N, "small", "    fact_restore_timestamp = fact_history", '''    others = {t: spark.sql(f"DESCRIBE HISTORY {t} LIMIT 1").first()["timestamp"]
              for t in ("Integration.StockHolding_Staging", "Integration.Lineage", "Integration.ETL_Cutoff")}
    fact_restore_timestamp = fact_history''', "The undo step covered one of the four tables that change")
fix(N, "small", "    if fact_restore_timestamp:\n        try:\n", '''    if fact_restore_timestamp:
        try:
            for table, moment in others.items():
                spark.sql(f"RESTORE TABLE {table} TO TIMESTAMP AS OF '{moment}'")
''', "Same as above")

# --- Who may see what ---
N = "sales_Application_DetermineCustomerAccess"
fix(N, "decision", '    return spark.createDataFrame([(1,)], ["AccessResult"])', '''    return spark.sql("""
        SELECT 1 AS AccessResult
        WHERE is_member('admins')
           OR is_account_group_member((SELECT sp.SalesTerritory || ' Sales'
                                       FROM Application.Cities AS c JOIN Application.StateProvinces AS sp ON c.StateProvinceID = sp.StateProvinceID
                                       WHERE c.CityID = :city))
    """, args={"city": city_id})''', "The converted function let everyone in and said so. Here admins see everything and each sales group sees its own territory; the website's shared login needs its own answer")


def repair(name, code):
    """Return the repaired program and the list of (kind, why) that were applied."""
    done = []
    for rule, kind, why in RULES:
        new = rule(code)
        if new != code: done.append((kind, why))
        code = new
    for n, kind, old, new, why in FIXES:
        if n != name: continue
        if isinstance(old, tuple):
            a = code.index(old[0]); b = code.index(old[1], a)
            code = code[:a] + new + code[b:]
        elif hasattr(old, "sub"):
            code, k = old.subn(new, code)
            assert k, (name, old.pattern)
        else:
            assert old in code, (name, old)
            code = code.replace(old, new)
        done.append((kind, why))
    return code, done
