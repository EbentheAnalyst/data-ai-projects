import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANSWERS = [json.loads(f.read_text()) for f in sorted((ROOT / "answers").glob("*.json"))]


def test_every_message_was_answered_once():
    messages = {m["n"]: m["message"] for m in json.loads((ROOT / "messages.json").read_text())}
    scored = [a for a in ANSWERS if a["n"] > 0]
    assert len(scored) == 72
    assert all(a["message"] == messages[a["n"]] and a["attempt"] == 1 for a in scored)


def test_scores_can_be_reproduced():
    before = json.loads((ROOT / "results/results.json").read_text())
    subprocess.run([sys.executable, ROOT / "score.py"], check=True, capture_output=True)
    after = json.loads((ROOT / "results/results.json").read_text())
    assert before == after
    assert after["summary"]["without page"]["by_round"] == [6, 6, 6]
    assert after["summary"]["with page"]["by_round"] == [11, 11, 11]


def test_same_figure_every_round_without_the_page():
    figures = defaultdict(set)
    for r in json.loads((ROOT / "results/results.json").read_text())["answers"]:
        if not r["page"]:
            figures[r["q"]].add(r["answer"] if isinstance(r["answer"], str) else round(r["answer"]) if r["answer"] > 1000 else r["answer"])
    assert len(figures) == 12 and all(len(v) == 1 for v in figures.values())


def test_no_workspace_details():
    for f in ROOT.rglob("*"):
        if f.suffix in {".json", ".md", ".py"} and f != Path(__file__).resolve():
            assert not re.search(r"dbc-[0-9a-f]{8}|cloud\.databricks\.com|[?&]o=\d+|/threads/", f.read_text()), f
