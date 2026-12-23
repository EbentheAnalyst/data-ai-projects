# Your Databricks bill is an ownership problem

Two pieces of SQL that put a name beside every dollar of Databricks spending. The first reports the last 30 days of cost by owner, including the part nobody owns. The second gives each team a view of its own costs without access to the full billing tables.

## Files

- `sql/1_spend_by_owner.sql`: cost by the `cost_owner` tag, at list price
- `sql/2_cost_owners.sql`: a table that matches each owner to a group
- `sql/3_team_costs.sql`: the view, filtered by the reader's group
- `sql/4_grants.sql`: the access a team needs
- `test/made_up_bill.sql`: 11 made-up bill lines and 5 made-up prices
- `test/make_test.py`: points the queries at the made-up bill and writes `test/run_in_databricks.sql`
- `results/results.json`: what the test returned

## Use it

You need access to `system.billing.usage` and `system.billing.list_prices`. Change `main.finops`, `finops-leads` and `marketing-team` to your own names, then run the files in order. Add a row to `cost_owners` for each team.

## Test it

Paste `test/run_in_databricks.sql` into the Databricks SQL editor and run it. A free Databricks workspace is enough. It creates one schema, `workspace.cost_ownership_test`, and every row of the two results should say `true`. The last line of the file shows how to delete the schema.

If you change a query, run `python test/make_test.py` to rebuild the script.

## What was tested

- Databricks SQL 2026.49, Databricks Free Edition, December 23, 2026. All 11 checks passed.
- The report and the view also ran against the real billing tables in that workspace. Those tables are empty in Free Edition, so they returned no rows.
- The view was tested with one user account, as a member of one team's group and not of another's.
- `sql/4_grants.sql` was not run with a real team group.
- Nothing was run on a company's live bill. Compare the total with your own usage dashboard before you rely on it.

## Limits

- Costs are at list price, before negotiated discounts, and don't include what your cloud provider charges for classic compute.
- The view trusts the tag. Use a compute policy to allow only owner names on your list.
