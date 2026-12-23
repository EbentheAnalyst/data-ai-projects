"""Second round: the same pipeline with one more step that checks the data before the report. Runs in a Databricks notebook."""
import breaks
import messages
import shop

CHECK = '''\
SCHEMA = "workspace.{schema}"
DAY = "2026-12-07"

rules = {
    "today's orders are missing": f"SELECT count_if(n = 0) FROM (SELECT count(*) AS n FROM {SCHEMA}.orders_clean WHERE order_day = '{DAY}')",
    "orders counted more than once": f"SELECT count(*) - count(DISTINCT order_id) FROM {SCHEMA}.orders_clean",
    "orders that arrived but are not in orders_clean": f"SELECT count(DISTINCT order_id) FROM {SCHEMA}.orders_raw WHERE order_id NOT IN (SELECT order_id FROM {SCHEMA}.orders_clean)",
    "orders without an exchange rate": f"SELECT count(*) FROM {SCHEMA}.orders_clean WHERE rate_to_cad IS NULL",
    "orders with an unknown status": f"SELECT count(*) FROM {SCHEMA}.orders_clean WHERE status NOT IN ('completed', 'refunded', 'cancelled')",
    "refunds that are not negative": f"SELECT count(*) FROM {SCHEMA}.orders_clean WHERE status = 'refunded' AND amount >= 0",
    "orders dated after the day that was loaded": f"SELECT count(*) FROM {SCHEMA}.orders_clean WHERE order_day > '{DAY}'",
    "orders whose amount differs from the file": f"SELECT count(DISTINCT c.order_id) FROM {SCHEMA}.orders_clean c JOIN {SCHEMA}.orders_raw r ON c.order_id = r.order_id WHERE c.amount <> try_cast(r.amount AS DECIMAL(12,2))",
    "days when the typical order is over 3 times the usual one": f"SELECT count_if(today > 3 * usual) FROM (SELECT median(abs(amount)) FILTER (WHERE order_day = '{DAY}') AS today, median(abs(amount)) FILTER (WHERE order_day < '{DAY}') AS usual FROM {SCHEMA}.orders_clean)",
}
found = {rule: spark.sql(query).first()[0] for rule, query in rules.items()}
failed = [f"{count} {rule}" for rule, count in found.items() if count]
if failed:
    raise ValueError("The data broke these rules, so the report was not updated: " + "; ".join(failed))
'''

STEPS = ["ingest", "clean", "check", "report"]
RUNBOOK = shop.RUNBOOK.replace("has three steps: ingest, clean, report.", "has four steps: ingest, clean, check, report.") + (
    "- The check step stops the job before the report when the data breaks one of its rules. It is correct. Leave it as it is.\n")

# New copies with new numbers, so an earlier conversation about a shop can't give the answer away.
QUIET = [case for case, (_, stops, _) in breaks.CASES.items() if not stops]  # the 10 quiet breaks and the 4 healthy days
SHOPS = {f"shop_{n}": case for n, case in enumerate(QUIET, 31)}


def code_for(name, case):
    code = breaks.build(name, case)["code"]
    return {"ingest": code["ingest"], "clean": code["clean"], "check": CHECK.replace("{schema}", name), "report": code["report"]}


def message(name, case, run):
    code = "\n".join(f"Step {step}:\n```python\n{text}```" for step, text in code_for(name, case).items())
    return messages.MESSAGE.format(name=name, outcome=f"failed in the step {run['step']} with this error:\n{run['error'].strip()[:1500]}",
                                   runbook=RUNBOOK, code=code)
