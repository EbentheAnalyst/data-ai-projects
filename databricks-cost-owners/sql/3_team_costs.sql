CREATE OR REPLACE VIEW main.finops.team_costs AS
WITH daily AS (
  SELECT
    u.usage_date,
    COALESCE(NULLIF(TRIM(u.custom_tags['cost_owner']), ''),
             'UNOWNED') AS cost_owner,
    u.billing_origin_product AS product,
    SUM(u.usage_quantity * p.pricing.effective_list.default) AS list_cost,
    SUM(IF(p.sku_name IS NULL, u.usage_quantity, 0)) AS unpriced_usage
  FROM system.billing.usage AS u
  LEFT JOIN system.billing.list_prices AS p
    ON  u.sku_name = p.sku_name
    AND u.cloud = p.cloud
    AND u.usage_unit = p.usage_unit
    AND u.usage_end_time >= p.price_start_time
    AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)
  GROUP BY ALL
)
SELECT usage_date, cost_owner, product, list_cost, unpriced_usage
FROM daily
WHERE is_account_group_member('finops-leads')
   OR EXISTS (
        SELECT 1
        FROM main.finops.cost_owners AS o
        WHERE o.cost_owner = daily.cost_owner
          AND is_account_group_member(o.group_name)
      )
