"""Works out the correct answers from the data and scores the 32 saved sessions.

python run.py online_retail_II.xlsx                 score the saved answers
python run.py online_retail_II.xlsx --folders out   also write the four sets of files the sessions received"""
import argparse
import json
import shutil
from pathlib import Path

from numbers_test import CONDITIONS, HERE, SHEETS, correct_answers, label, load, score


def write_folders(first, second, d, out):
    names = d[d.kind == "product sale"].groupby("code").Description.agg(lambda s: s.str.strip().mode()[0])
    clean = d.assign(name=d.code.map(names).fillna(d.Description), Country=d.Country.replace({"EIRE": "Ireland", "RSA": "South Africa"}), amount=d.amount.round(2))
    clean = clean[["Invoice", "InvoiceDate", "kind", "code", "name", "Quantity", "Price", "amount", "Customer ID", "Country"]]
    clean.columns = ["invoice", "invoice_time", "line_type", "product_code", "product_name", "quantity", "unit_price", "amount", "customer_id", "country"]
    for c in CONDITIONS:
        folder = Path(out) / c
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copy(HERE / "questions.md", folder)
        if c.startswith("raw"):
            for part, sheet in zip((first, second), SHEETS):
                part.to_csv(folder / f"{sheet}.csv", index=False)
        else:
            clean.to_csv(folder / "sales_lines.csv", index=False)
        if c.endswith("page"):
            shutil.copy(HERE / f"how-we-measure-{'raw' if c.startswith('raw') else 'clean'}.md", folder / "how-we-measure.md")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("xlsx")
    ap.add_argument("--folders")
    a = ap.parse_args()
    first, second = load(a.xlsx)
    d = label(first, second)
    key = correct_answers(d)
    marks = score(key)
    result = {"key": key, "conditions": {c: {"right": sum(sum(s.values()) for s in ss), "of": 12 * len(ss), "by_session": [sum(s.values()) for s in ss],
              "by_question": {q: sum(s[q] for s in ss) for q in range(1, 13)}} for c, ss in marks.items()}}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results/results.json").write_text(json.dumps(result, indent=1))
    for c, r in result["conditions"].items():
        print(f"{CONDITIONS[c]:28}{r['right']:3} of {r['of']}  ({100 * r['right'] / r['of']:.0f}%)")
    if a.folders:
        write_folders(first, second, d, a.folders)
