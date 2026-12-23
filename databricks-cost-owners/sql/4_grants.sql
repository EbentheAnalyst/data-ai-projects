-- The team gets the view and nothing underneath it.
GRANT USE CATALOG ON CATALOG main TO `marketing-team`;
GRANT USE SCHEMA ON SCHEMA main.finops TO `marketing-team`;
GRANT SELECT ON VIEW main.finops.team_costs TO `marketing-team`;
