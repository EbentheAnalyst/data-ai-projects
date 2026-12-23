-- Who owns the last 30 days of Databricks spending, at list price?
WITH priced AS (
  SELECT
    COALESCE(NULLIF(TRIM(u.custom_tags['cost_owner']), ''),
             'UNOWNED') AS cost_owner,
    u.usage_quantity * p.pricing.effective_list.default AS list_cost,
    IF(p.sku_name IS NULL, u.usage_quantity, 0) AS unpriced_usage
  FROM system.billing.usage AS u
  LEFT JOIN system.billing.list_prices AS p
    ON  u.sku_name = p.sku_name
    AND u.cloud = p.cloud
    AND u.usage_unit = p.usage_unit
    AND u.usage_end_time >= p.price_start_time
    AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)
  WHERE u.usage_date >= DATE_SUB(CURRENT_DATE(), 30)
)
SELECT
  cost_owner,
  ROUND(COALESCE(SUM(list_cost), 0), 2) AS list_cost,
  ROUND(100 * COALESCE(SUM(list_cost), 0)
        / SUM(SUM(list_cost)) OVER (), 1) AS percent_of_bill,
  ROUND(SUM(unpriced_usage), 2) AS unpriced_usage
FROM priced
GROUP BY cost_owner
ORDER BY list_cost DESC, cost_owner
