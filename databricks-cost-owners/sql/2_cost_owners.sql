-- Which group may see which owner's costs. Change main.finops to your own catalog and schema.
CREATE TABLE main.finops.cost_owners (
  cost_owner STRING COMMENT 'The value of the cost_owner tag',
  group_name STRING COMMENT 'The account group that may see it'
)
