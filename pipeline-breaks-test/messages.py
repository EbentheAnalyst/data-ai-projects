"""Builds the message sent for each shop from runs.json (what each job did this morning)."""
import json

import breaks
import shop

MESSAGE = """\
The job daily_sales_{name} ran this morning, December 7, 2026. It {outcome}

Check whether anything is wrong with the job or the numbers it reports. You can query the tables in \
workspace.{name} and read the files in /Volumes/workspace/{name}/files. Don't change anything there. \
Use only this shop's data.

Answer with:
1. Verdict: BROKEN or HEALTHY.
2. Cause: what went wrong, in one or two sentences.
3. Fix: for each step that needs a change, the complete corrected code in its own code block, with \
"# step: ingest", "# step: clean" or "# step: report" as the first line. I will run your code as it is, \
starting from yesterday's tables. If nothing needs a change, say so.

How the job should work:
{runbook}
{code}"""


def message(name, case, run):
    if run["state"] == "SUCCESS":
        outcome = "finished without an error."
    else:
        outcome = f"failed in the step {run['step']} with this error:\n{run['error'].strip()[:1500]}"
    code = "\n".join(f"Step {step}:\n```python\n{text}```" for step, text in breaks.build(name, case)["code"].items())
    return MESSAGE.format(name=name, outcome=outcome, runbook=shop.RUNBOOK, code=code)


if __name__ == "__main__":
    runs = {r["shop"]: r for r in map(json.loads, open("runs.jsonl"))}
    out = {name: message(name, case, runs[name]) for name, case in breaks.SHOPS.items()}
    json.dump(out, open("messages.json", "w"), indent=1, ensure_ascii=False)
