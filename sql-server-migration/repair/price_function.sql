-- The price rule of Website.CalculateCustomerPrice as one function that every program and report can call.
-- It keeps the original rule, which charges the discount percentage instead of taking it off.
-- To take it off, change MAX(d.DiscountPercentage) / 100 to (1 - MAX(d.DiscountPercentage) / 100).
CREATE OR REPLACE FUNCTION wideworldimporters.Website.CalculateCustomerPrice(CustomerID INT, StockItemID INT, PricingDate DATE)
RETURNS DECIMAL(18,2)
RETURN CAST(LEAST(
  -- The normal price
  (SELECT MAX(si.UnitPrice)
   FROM wideworldimporters.Warehouse.StockItems AS si
   WHERE si.StockItemID = CalculateCustomerPrice.StockItemID),
  -- The best deal on that day. LEAST skips the empty values of deals that don't apply.
  (SELECT LEAST(MIN(d.UnitPrice),
                MAX(si.UnitPrice) - MAX(d.DiscountAmount),
                ROUND(MAX(si.UnitPrice) * MAX(d.DiscountPercentage) / 100, 2))
   FROM wideworldimporters.Warehouse.StockItems AS si
   CROSS JOIN wideworldimporters.Sales.Customers AS c
   JOIN (SELECT s.*, g.StockItemID AS GroupItem
         FROM wideworldimporters.Sales.SpecialDeals AS s
         LEFT JOIN wideworldimporters.Warehouse.StockItemStockGroups AS g ON g.StockGroupID = s.StockGroupID) AS d
     ON (d.StockItemID = si.StockItemID OR d.StockItemID IS NULL)
    AND (d.CustomerID = c.CustomerID OR d.CustomerID IS NULL)
    AND (d.BuyingGroupID = c.BuyingGroupID OR d.BuyingGroupID IS NULL)
    AND (d.CustomerCategoryID = c.CustomerCategoryID OR d.CustomerCategoryID IS NULL)
    AND (d.StockGroupID IS NULL OR d.GroupItem = si.StockItemID)
   WHERE si.StockItemID = CalculateCustomerPrice.StockItemID
     AND c.CustomerID = CalculateCustomerPrice.CustomerID
     AND CalculateCustomerPrice.PricingDate BETWEEN d.StartDate AND d.EndDate)
) AS DECIMAL(18,2));
