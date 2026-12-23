"""Reads Genie's code out of a reply, and adds up results/results.json. Rules: scoring.md."""
import json
import re
from pathlib import Path
from statistics import median

BLOCK = re.compile(r"```[a-z]*\n(.*?)```", re.S)
HEAD = re.compile(r"#\s*step:\s*(ingest|clean|report)", re.I)


def code_in(reply):
    """{step: code} from the reply's code blocks. A block that isn't labelled is ignored."""
    found = {}
    for block in BLOCK.findall(reply):
        head = HEAD.match(block.strip())
        if head:
            found[head[1].lower()] = block.strip() + "\n"
    return found


def verdict(reply):
    words = re.findall(r"\b(BROKEN|HEALTHY)\b", reply)
    return words[0] if words else None


def main():
    results = json.loads((Path(__file__).parent / "results/results.json").read_text())
    first, second = results["first_round"], results["with_checks"]
    for stopped, label in ((True, "job stopped"), (False, "numbers wrong")):
        group = [r for r in first if r["cause"] and r["job_stopped"] == stopped]
        print(f"{label}: cause found {sum(r['cause_found'] for r in group)}, fixed {sum(r['fixed'] for r in group)} of {len(group)}")
    healthy = [r for r in first if not r["cause"]]
    print(f"healthy: {sum(r['false_alarm'] for r in healthy)} of {len(healthy)} called broken")
    asked = [r for r in second if r["asked"]]
    print(f"with checks: {sum(r['stopped_by_check'] for r in asked)} stopped, cause found {sum(r['cause_found'] for r in asked)}, fixed {sum(r['fixed'] for r in asked)} of {len(asked)}; "
          f"{sum(r['stopped_by_check'] for r in second if not r['asked'])} healthy days stopped")
    print(f"median seconds: {median(r['seconds'] for r in first):g}, with checks {median(r['seconds'] for r in asked):g}")


if __name__ == "__main__":
    main()
