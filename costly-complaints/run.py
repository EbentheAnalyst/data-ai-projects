"""Runs the project from the public files to results/results.json.

python run.py data      downloads about 1.4 GB into data/ the first time, then takes about six minutes on four cores

The AI's reading is not repeated here. Its 4,000 saved answers are in ai/answers.jsonl, and ai/prompt.md is what it was asked."""
import json
import sys
import zipfile
from pathlib import Path
from urllib.request import urlretrieve

import pandas as pd

import compare as m
import complaints as c

HERE = Path(__file__).parent
SITE = "https://files.consumerfinance.gov/f/documents/"
FILES = [f"CCDB_Export_{x}.zip" for x in """1_December_2011_through_April_2018 2_May_2018_through_April_2021 3_May_2021_through_October_2022 4_November_2022_through_August_2023
5_September_2023_through_March_2024 6_April_2024_through_July_2024 7_August_2024_through_October_2024 8_November_2024_through_December_2024 9_January_2025_through_February_2025
10_March_2025_through_April_2025 11_May_2025_through_June_2025 12_July_2025_through_August_2025 13_September_2025_through_October_2025 14_November_2025_through_December_2025
15_January_2026_through_February_2026 16_March_2026 17_April_2026 18_May_2026 19_June_2026 20_July_2026 21_August_2026""".split()]
PRODUCTS = ["Checking or savings account", "Credit card", "Credit card or prepaid card"]
NOT_BANKING = "prepaid|Gift|Payroll|Government"


def load(folder):
    """Bank account and credit card complaints that come with a story. Everything else is dropped while reading, to save memory."""
    folder, parts, total, stories = Path(folder), [], 0, 0
    folder.mkdir(exist_ok=True)
    for name in FILES:
        if not (folder / name).exists():
            print("downloading", name, flush=True)
            urlretrieve(SITE + name, folder / name)
        with zipfile.ZipFile(folder / name) as z:
            for d in pd.read_csv(z.open(name.replace(".zip", ".csv")), dtype=str, chunksize=100_000, keep_default_na=False):
                told = d["Consumer complaint narrative"].str.strip() != ""
                total, stories = total + len(d), stories + int(told.sum())
                parts.append(d[told & d.Product.isin(PRODUCTS) & ~d["Sub-product"].str.contains(NOT_BANKING)])
    return pd.concat(parts, ignore_index=True).replace({"": None}), total, stories


if __name__ == "__main__":
    raw, total, stories = load(sys.argv[1] if len(sys.argv) > 1 else "data")
    d, steps = c.clean(raw)
    out = {"all_complaints": total, "with_story": stories, "cleaning": steps, "payout_rate": float(d.paid.mean())}
    print(steps, flush=True)

    # Learn from the past, test on the future. The sample for the AI's reading starts where the training stops.
    train = d[(d.received >= "2024-07") & (d.received < "2025-10")]
    later = d[(d.received >= "2025-10") & (d.received < "2026-07")].copy()
    for name, Model in (("form", c.Form), ("words", c.Words), ("full", c.Full)):
        later[name] = Model().fit(train, train.paid).predict(later)
    new = later[later.received >= "2026"]
    out["train"], out["new"] = len(train), len(new)
    out["models_without_ai"] = {k: c.scores(new.paid, new[k]) for k in ("form", "words", "full")}
    out["by_issue"] = {k: [int(v["size"]), float(v["mean"])] for k, v in new.groupby("issue").paid.agg(["size", "mean"]).query("size >= 500").sort_values("mean").iterrows()}

    s = pd.read_csv(HERE / "ai/sample.csv", dtype=str).merge(later, on="complaint_id", validate="1:1").merge(pd.read_json(HERE / "ai/answers.jsonl", lines=True), on="id", validate="1:1")
    assert len(s) == 4000
    first = s[s.part != "confirm"].reset_index(drop=True)
    test = first[first.part == "test"]
    preds = m.compare(first)
    out["first_test"], out["first_gaps"] = m.ranges(test.paid, preds, [("full+guess", "full"), ("full+ai", "full"), ("full+facts", "full"), ("form+ai", "full"), ("guess", "full"), ("small_ai", "small_words")])
    out["first_within"] = m.within(test.assign(**{k: preds[k] for k in ("full+guess", "full+ai")}), ["full", "payout_chance", "full+guess", "full+ai"])

    fresh, out["second_test"] = m.confirm(s)
    out["second_size"], out["second_paid"] = len(fresh), int(fresh.paid.sum())
    big = new[new.company.isin(fresh.company.unique())].reset_index(drop=True)
    rates = big.groupby("company").paid.mean()
    out["eight_companies"] = {"complaints": len(big), "lowest_rate": float(rates.min()), "highest_rate": float(rates.max()), "top_fifth": {k: m.top_fifth_by_company(big, k) for k in ("form", "full")}}
    bands = pd.cut(s.money.fillna(-1), [-2, -0.5, 200, 1000, float("inf")], labels=["none given", "up to $200", "$200 to $1,000", "over $1,000"])
    out["by_money"] = {k: [int(v["size"]), float(v["mean"])] for k, v in s.groupby(bands, observed=True).paid.agg(["size", "mean"]).iterrows()}

    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results/results.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in ("models_without_ai", "second_test")}, indent=1))
