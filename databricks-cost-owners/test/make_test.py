"""Points the queries in sql/ at the made-up bill and writes one script to run in Databricks.

Run: python test/make_test.py, then paste test/run_in_databricks.sql into the SQL editor."""
from pathlib import Path

ROOT = Path(__file__).parent.parent
SCHEMA = "workspace.cost_ownership_test"
SWAP = {
    "system.billing": SCHEMA,
    "main.finops": SCHEMA,
    "'finops-leads'": "'no-such-group'",  # so the person running the test is an ordinary team member
}


def on_test_data(name):
    """Returns a query from sql/ without its comments, reading the made-up tables."""
    sql = "\n".join(l for l in (ROOT / "sql" / name).read_text().strip().splitlines() if not l.startswith("--"))
    for real, test in SWAP.items():
        sql = sql.replace(real, test)
    return sql


def check(name, sql):
    return f"SELECT '{name}' AS test, {sql} AS passed"


REPORT = on_test_data("1_spend_by_owner.sql")
# Shortcuts people take, each built from the real query so only one thing changes.
NO_DATES = REPORT.replace("    AND u.usage_end_time >= p.price_start_time\n", "").replace(
    "    AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)\n", "")
INNER = REPORT.replace("LEFT JOIN", "JOIN")
ORIGINALS = REPORT.replace("CURRENT_DATE(), 30)", "CURRENT_DATE(), 30)\n    AND u.record_type = 'ORIGINAL'")
assert len({REPORT, NO_DATES, INNER, ORIGINALS}) == 4
QUERIES = {"report": REPORT, "report_no_price_dates": NO_DATES, "report_inner_join": INNER, "report_originals_only": ORIGINALS}
total = lambda q: f"SELECT SUM(list_cost) FROM {SCHEMA}.{q}"
pick = lambda owner, col="list_cost": f"SELECT {col} FROM {SCHEMA}.report WHERE cost_owner = '{owner}'"

CHECKS = [
    ("the bill adds up to 1500", f"({total('report')}) = 1500"),
    ("finance uses the price on the day", f"({pick('finance')}) = 300"),
    ("marketing includes the correction", f"({pick('marketing')}) = 500"),
    ("missing and empty tags are both unowned", f"({pick('UNOWNED')}) = 500"),
    ("unowned share is 33.3 percent", f"({pick('UNOWNED', 'percent_of_bill')}) = 33.3"),
    ("usage without a price is reported", f"({pick('sales', 'unpriced_usage')}) = 500"),
    ("ignoring price dates overstates the bill", f"({total('report_no_price_dates')}) = 1900"),
    ("leaving out corrections overstates the bill", f"({total('report_originals_only')}) = 1700"),
    ("an inner join hides the unpriced usage", f"(SELECT SUM(unpriced_usage) FROM {SCHEMA}.report_inner_join) = 0"),
]
VIEW = f"{SCHEMA}.team_costs"
CHECKS_VIEW = [
    ("a team member sees only their own team", f"(SELECT array_join(collect_set(cost_owner), ',') FROM {VIEW}) = 'marketing'"),
    ("the view gives marketing the right total", f"(SELECT SUM(list_cost) FROM {VIEW}) = 500"),
]


def statements():
    yield f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"
    for s in (ROOT / "test/made_up_bill.sql").read_text().split(";\n"):
        if s.strip():
            yield s.strip().removesuffix(";")
    for name, q in QUERIES.items():
        yield f"CREATE OR REPLACE VIEW {SCHEMA}.{name} AS\n{q}"
    yield "\nUNION ALL ".join(check(n, q) for n, q in CHECKS)
    yield on_test_data("2_cost_owners.sql").replace("CREATE TABLE", "CREATE OR REPLACE TABLE")
    # Everyone is in the group "account users", so whoever runs this counts as the marketing team.
    yield f"INSERT INTO {SCHEMA}.cost_owners VALUES ('marketing', 'account users'), ('finance', 'no-such-group')"
    yield on_test_data("3_team_costs.sql")
    yield "\nUNION ALL ".join(check(n, q) for n, q in CHECKS_VIEW)


if __name__ == "__main__":
    out = ROOT / "test/run_in_databricks.sql"
    out.write_text("-- Made by make_test.py. Every row of the two results should say true.\n"
                   + ";\n\n".join(statements()) + ";\n\n-- To clean up: DROP SCHEMA " + SCHEMA + " CASCADE\n")
    print(out)
