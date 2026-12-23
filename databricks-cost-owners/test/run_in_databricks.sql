-- Made by make_test.py. Every row of the two results should say true.
CREATE SCHEMA IF NOT EXISTS workspace.cost_ownership_test;

-- Eleven made-up bill lines and five made-up prices, small enough to check by hand.
-- Only the columns the queries use. Dates count back from today, so the 30-day window always works.
CREATE OR REPLACE TABLE workspace.cost_ownership_test.list_prices AS
SELECT sku_name, 'AWS' AS cloud, 'DBU' AS usage_unit,
       CAST(DATE_SUB(CURRENT_DATE(), starts) AS TIMESTAMP) AS price_start_time,
       CAST(DATE_SUB(CURRENT_DATE(), ends) AS TIMESTAMP) AS price_end_time,
       named_struct('effective_list', named_struct('default', CAST(price AS DECIMAL(38,18)))) AS pricing
FROM VALUES
  ('JOBS',        400, 10,   0.10),
  ('JOBS',         10, NULL, 0.20),
  ('SQL',         400, NULL, 0.50),
  ('ALL_PURPOSE', 400, NULL, 0.40),
  ('STORAGE',     400, NULL, 0.05)
  AS t(sku_name, starts, ends, price);

CREATE OR REPLACE TABLE workspace.cost_ownership_test.usage AS
SELECT line, sku_name, 'AWS' AS cloud, 'DBU' AS usage_unit,
       DATE_SUB(CURRENT_DATE(), days_ago) AS usage_date,
       CAST(DATE_SUB(CURRENT_DATE(), days_ago) AS TIMESTAMP) + INTERVAL 9 HOURS AS usage_end_time,
       CAST(quantity AS DECIMAL(38,18)) AS usage_quantity,
       IF(owner IS NULL, map('project', 'none'), map('cost_owner', owner)) AS custom_tags,
       record_type, product AS billing_origin_product
FROM VALUES
  ( 1, 'JOBS',        20, 1000, 'finance',   'ORIGINAL',    'JOBS'),         -- 100, old price
  ( 2, 'JOBS',         5, 1000, 'finance',   'ORIGINAL',    'JOBS'),         -- 200, new price
  ( 3, 'SQL',         12,  800, 'marketing', 'ORIGINAL',    'SQL'),          -- 400
  ( 4, 'SQL',          8,  600, 'marketing', 'ORIGINAL',    'SQL'),          -- 300, wrong
  ( 5, 'SQL',          8, -600, 'marketing', 'RETRACTION',  'SQL'),          -- cancels line 4
  ( 6, 'SQL',          8,  200, 'marketing', 'RESTATEMENT', 'SQL'),          -- 100, corrected
  ( 7, 'ALL_PURPOSE', 15, 1000, NULL,        'ORIGINAL',    'ALL_PURPOSE'),  -- 400, no owner tag
  ( 8, 'ALL_PURPOSE',  3,  250, '',          'ORIGINAL',    'ALL_PURPOSE'),  -- 100, empty owner tag
  ( 9, 'NEW_PRODUCT',  2,  500, 'sales',     'ORIGINAL',    'NEW_PRODUCT'),  -- no price yet
  (10, 'SQL',         45, 2000, 'finance',   'ORIGINAL',    'SQL'),          -- 45 days old, outside the window
  (11, 'JOBS',         1, 1000, 'sales',     'ORIGINAL',    'JOBS')          -- 200, new price
  AS t(line, sku_name, days_ago, quantity, owner, record_type, product);

CREATE OR REPLACE VIEW workspace.cost_ownership_test.report AS
WITH priced AS (
  SELECT
    COALESCE(NULLIF(TRIM(u.custom_tags['cost_owner']), ''),
             'UNOWNED') AS cost_owner,
    u.usage_quantity * p.pricing.effective_list.default AS list_cost,
    IF(p.sku_name IS NULL, u.usage_quantity, 0) AS unpriced_usage
  FROM workspace.cost_ownership_test.usage AS u
  LEFT JOIN workspace.cost_ownership_test.list_prices AS p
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
ORDER BY list_cost DESC, cost_owner;

CREATE OR REPLACE VIEW workspace.cost_ownership_test.report_no_price_dates AS
WITH priced AS (
  SELECT
    COALESCE(NULLIF(TRIM(u.custom_tags['cost_owner']), ''),
             'UNOWNED') AS cost_owner,
    u.usage_quantity * p.pricing.effective_list.default AS list_cost,
    IF(p.sku_name IS NULL, u.usage_quantity, 0) AS unpriced_usage
  FROM workspace.cost_ownership_test.usage AS u
  LEFT JOIN workspace.cost_ownership_test.list_prices AS p
    ON  u.sku_name = p.sku_name
    AND u.cloud = p.cloud
    AND u.usage_unit = p.usage_unit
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
ORDER BY list_cost DESC, cost_owner;

CREATE OR REPLACE VIEW workspace.cost_ownership_test.report_inner_join AS
WITH priced AS (
  SELECT
    COALESCE(NULLIF(TRIM(u.custom_tags['cost_owner']), ''),
             'UNOWNED') AS cost_owner,
    u.usage_quantity * p.pricing.effective_list.default AS list_cost,
    IF(p.sku_name IS NULL, u.usage_quantity, 0) AS unpriced_usage
  FROM workspace.cost_ownership_test.usage AS u
  JOIN workspace.cost_ownership_test.list_prices AS p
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
ORDER BY list_cost DESC, cost_owner;

CREATE OR REPLACE VIEW workspace.cost_ownership_test.report_originals_only AS
WITH priced AS (
  SELECT
    COALESCE(NULLIF(TRIM(u.custom_tags['cost_owner']), ''),
             'UNOWNED') AS cost_owner,
    u.usage_quantity * p.pricing.effective_list.default AS list_cost,
    IF(p.sku_name IS NULL, u.usage_quantity, 0) AS unpriced_usage
  FROM workspace.cost_ownership_test.usage AS u
  LEFT JOIN workspace.cost_ownership_test.list_prices AS p
    ON  u.sku_name = p.sku_name
    AND u.cloud = p.cloud
    AND u.usage_unit = p.usage_unit
    AND u.usage_end_time >= p.price_start_time
    AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)
  WHERE u.usage_date >= DATE_SUB(CURRENT_DATE(), 30)
    AND u.record_type = 'ORIGINAL'
)
SELECT
  cost_owner,
  ROUND(COALESCE(SUM(list_cost), 0), 2) AS list_cost,
  ROUND(100 * COALESCE(SUM(list_cost), 0)
        / SUM(SUM(list_cost)) OVER (), 1) AS percent_of_bill,
  ROUND(SUM(unpriced_usage), 2) AS unpriced_usage
FROM priced
GROUP BY cost_owner
ORDER BY list_cost DESC, cost_owner;

SELECT 'the bill adds up to 1500' AS test, (SELECT SUM(list_cost) FROM workspace.cost_ownership_test.report) = 1500 AS passed
UNION ALL SELECT 'finance uses the price on the day' AS test, (SELECT list_cost FROM workspace.cost_ownership_test.report WHERE cost_owner = 'finance') = 300 AS passed
UNION ALL SELECT 'marketing includes the correction' AS test, (SELECT list_cost FROM workspace.cost_ownership_test.report WHERE cost_owner = 'marketing') = 500 AS passed
UNION ALL SELECT 'missing and empty tags are both unowned' AS test, (SELECT list_cost FROM workspace.cost_ownership_test.report WHERE cost_owner = 'UNOWNED') = 500 AS passed
UNION ALL SELECT 'unowned share is 33.3 percent' AS test, (SELECT percent_of_bill FROM workspace.cost_ownership_test.report WHERE cost_owner = 'UNOWNED') = 33.3 AS passed
UNION ALL SELECT 'usage without a price is reported' AS test, (SELECT unpriced_usage FROM workspace.cost_ownership_test.report WHERE cost_owner = 'sales') = 500 AS passed
UNION ALL SELECT 'ignoring price dates overstates the bill' AS test, (SELECT SUM(list_cost) FROM workspace.cost_ownership_test.report_no_price_dates) = 1900 AS passed
UNION ALL SELECT 'leaving out corrections overstates the bill' AS test, (SELECT SUM(list_cost) FROM workspace.cost_ownership_test.report_originals_only) = 1700 AS passed
UNION ALL SELECT 'an inner join hides the unpriced usage' AS test, (SELECT SUM(unpriced_usage) FROM workspace.cost_ownership_test.report_inner_join) = 0 AS passed;

CREATE OR REPLACE TABLE workspace.cost_ownership_test.cost_owners (
  cost_owner STRING COMMENT 'The value of the cost_owner tag',
  group_name STRING COMMENT 'The account group that may see it'
);

INSERT INTO workspace.cost_ownership_test.cost_owners VALUES ('marketing', 'account users'), ('finance', 'no-such-group');

CREATE OR REPLACE VIEW workspace.cost_ownership_test.team_costs AS
WITH daily AS (
  SELECT
    u.usage_date,
    COALESCE(NULLIF(TRIM(u.custom_tags['cost_owner']), ''),
             'UNOWNED') AS cost_owner,
    u.billing_origin_product AS product,
    SUM(u.usage_quantity * p.pricing.effective_list.default) AS list_cost,
    SUM(IF(p.sku_name IS NULL, u.usage_quantity, 0)) AS unpriced_usage
  FROM workspace.cost_ownership_test.usage AS u
  LEFT JOIN workspace.cost_ownership_test.list_prices AS p
    ON  u.sku_name = p.sku_name
    AND u.cloud = p.cloud
    AND u.usage_unit = p.usage_unit
    AND u.usage_end_time >= p.price_start_time
    AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)
  GROUP BY ALL
)
SELECT usage_date, cost_owner, product, list_cost, unpriced_usage
FROM daily
WHERE is_account_group_member('no-such-group')
   OR EXISTS (
        SELECT 1
        FROM workspace.cost_ownership_test.cost_owners AS o
        WHERE o.cost_owner = daily.cost_owner
          AND is_account_group_member(o.group_name)
      );

SELECT 'a team member sees only their own team' AS test, (SELECT array_join(collect_set(cost_owner), ',') FROM workspace.cost_ownership_test.team_costs) = 'marketing' AS passed
UNION ALL SELECT 'the view gives marketing the right total' AS test, (SELECT SUM(list_cost) FROM workspace.cost_ownership_test.team_costs) = 500 AS passed;

-- To clean up: DROP SCHEMA workspace.cost_ownership_test CASCADE
