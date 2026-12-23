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
