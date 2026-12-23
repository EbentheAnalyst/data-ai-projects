# Databricks notebook source
# COMMAND ----------
# Import necessary modules
from datetime import datetime
from pyspark.sql import functions as F

# COMMAND ----------
# --------------------------------------------------------------
# Define a Python function that mimics the T‑SQL scalar function
# Website.CalculateCustomerPrice. The function receives three
# parameters (customer_id, stock_item_id, pricing_date) and
# returns the calculated price as a Python float (decimal(18,2)).
# --------------------------------------------------------------

def calculate_customer_price(customer_id: int, stock_item_id: int, pricing_date: str) -> float:
    """
    Calculate the price for a given customer and stock item
    on a specific pricing date, applying special deals and
    discounts as defined in the original T‑SQL logic.
    
    Parameters
    ----------
    customer_id : int
        Identifier of the customer.
    stock_item_id : int
        Identifier of the stock item.
    pricing_date : str
        Date string in 'yyyy-MM-dd' format (or any format
        parsable by Spark's to_date()).
    
    Returns
    -------
    float
        The calculated price (rounded to 2 decimal places).
    """
    # ------------------------------------------------------------------
    # Helper: build the common filter clause used in all three
    # sub‑queries that retrieve special‑deal information.
    # ------------------------------------------------------------------
    filter_clause = f"""
        ((sd.StockItemID = {stock_item_id}) OR (sd.StockItemID IS NULL))
        AND ((sd.CustomerID = {customer_id}) OR (sd.CustomerID IS NULL))
        AND ((sd.BuyingGroupID = bg.BuyingGroupID) OR (sd.BuyingGroupID IS NULL))
        AND ((sd.CustomerCategoryID = cc.CustomerCategoryID) OR (sd.CustomerCategoryID IS NULL))
        AND ((sd.StockGroupID IS NULL) OR EXISTS (
            SELECT 1
            FROM Warehouse.StockItemStockGroups AS sisg
            WHERE sisg.StockItemID = {stock_item_id}
              AND sisg.StockGroupID = sd.StockGroupID
        ))
        AND sd.StartDate <= to_date('{pricing_date}')
        AND sd.EndDate   >= to_date('{pricing_date}')
    """

    # ------------------------------------------------------------------
    # 1. Retrieve BuyingGroupID and CustomerCategoryID for the customer.
    # ------------------------------------------------------------------
    cust_info_sql = f"""
        SELECT
            BuyingGroupID,
            CustomerCategoryID
        FROM Sales.Customers
        WHERE CustomerID = {customer_id}
        LIMIT 1
    """
    cust_info = spark.sql(cust_info_sql).collect()
    if not cust_info:
        raise ValueError(f"CustomerID {customer_id} not found.")
    buying_group_id = "NULL" if cust_info[0]["BuyingGroupID"] is None else cust_info[0]["BuyingGroupID"]
    customer_category_id = "NULL" if cust_info[0]["CustomerCategoryID"] is None else cust_info[0]["CustomerCategoryID"]

    # ------------------------------------------------------------------
    # 2. Retrieve the base UnitPrice for the stock item.
    # ------------------------------------------------------------------
    unit_price_sql = f"""
        SELECT UnitPrice
        FROM Warehouse.StockItems
        WHERE StockItemID = {stock_item_id}
        LIMIT 1
    """
    unit_price_row = spark.sql(unit_price_sql).collect()
    if not unit_price_row:
        raise ValueError(f"StockItemID {stock_item_id} not found.")
    unit_price = unit_price_row[0]["UnitPrice"]

    # Initialise the calculated price with the base unit price.
    calculated_price = unit_price

    # ------------------------------------------------------------------
    # 3. LowestUnitPrice from SpecialDeals (if any).
    # ------------------------------------------------------------------
    lowest_price_sql = f"""
        SELECT MIN(sd.UnitPrice) AS LowestUnitPrice
        FROM Sales.SpecialDeals AS sd
        LEFT JOIN (SELECT {buying_group_id} AS BuyingGroupID) AS bg ON 1=1
        LEFT JOIN (SELECT {customer_category_id} AS CustomerCategoryID) AS cc ON 1=1
        WHERE {filter_clause}
          AND sd.UnitPrice IS NOT NULL
    """
    lowest_price_row = spark.sql(lowest_price_sql).collect()[0]
    lowest_unit_price = lowest_price_row["LowestUnitPrice"]
    if lowest_unit_price is not None and lowest_unit_price < unit_price:
        calculated_price = lowest_unit_price

    # ------------------------------------------------------------------
    # 4. HighestDiscountAmount from SpecialDeals (if any).
    # ------------------------------------------------------------------
    highest_discount_amount_sql = f"""
        SELECT MAX(sd.DiscountAmount) AS HighestDiscountAmount
        FROM Sales.SpecialDeals AS sd
        LEFT JOIN (SELECT {buying_group_id} AS BuyingGroupID) AS bg ON 1=1
        LEFT JOIN (SELECT {customer_category_id} AS CustomerCategoryID) AS cc ON 1=1
        WHERE {filter_clause}
          AND sd.DiscountAmount IS NOT NULL
    """
    highest_discount_amount_row = spark.sql(highest_discount_amount_sql).collect()[0]
    highest_discount_amount = highest_discount_amount_row["HighestDiscountAmount"]
    if highest_discount_amount is not None:
        candidate_price = unit_price - highest_discount_amount
        if candidate_price < calculated_price:
            calculated_price = candidate_price

    # ------------------------------------------------------------------
    # 5. HighestDiscountPercentage from SpecialDeals (if any).
    # ------------------------------------------------------------------
    highest_discount_pct_sql = f"""
        SELECT MAX(sd.DiscountPercentage) AS HighestDiscountPercentage
        FROM Sales.SpecialDeals AS sd
        LEFT JOIN (SELECT {buying_group_id} AS BuyingGroupID) AS bg ON 1=1
        LEFT JOIN (SELECT {customer_category_id} AS CustomerCategoryID) AS cc ON 1=1
        WHERE {filter_clause}
          AND sd.DiscountPercentage IS NOT NULL
    """
    highest_discount_pct_row = spark.sql(highest_discount_pct_sql).collect()[0]
    highest_discount_pct = highest_discount_pct_row["HighestDiscountPercentage"]
    if highest_discount_pct is not None:
        # Apply percentage discount to the original unit price
        discounted_unit_price = calculated_price.__class__(unit_price * highest_discount_pct / 100).quantize(calculated_price.__class__("0.01"), rounding="ROUND_HALF_UP")
        if discounted_unit_price < calculated_price:
            calculated_price = discounted_unit_price

    # ------------------------------------------------------------------
    # Final rounding to match DECIMAL(18,2) semantics.
    # ------------------------------------------------------------------
    return round(calculated_price, 2)

