"""Checks each of Genie's 28 answers against the figure worked out from FEMA's files (results/from_source.json).

python trace_answers.py"""
import json
import re
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HERE = Path(__file__).parent
SOURCE = json.loads((HERE / "results/from_source.json").read_text())
ANSWERS = json.loads((HERE / "answers/genie.json").read_text())
FIGURE = {1: "q1_total", 2: "q2_claims", 3: "q3_no_payment", 5: "q5_lee_county", 6: "q6_helene_florida", 7: "q7_largest", 8: "q8_idalia_paid", 9: "q9_milton_contents", 10: "q10_paid_2026"}


def said(answer):
    """The first figure in the answer and the size of its last digit: '$4.92 billion' gives 4920000000 and 10000000."""
    text, big = re.search(r"\$?((?:\d[\d,]*)(?:\.\d+)?)%?( billion| million)?", re.sub(r"\(ID \d+\)", "", answer)).groups()
    scale = {None: 1, " million": 10**6, " billion": 10**9}[big]
    number = Decimal(text.replace(",", ""))
    return number * scale, Decimal(1).scaleb(number.as_tuple().exponent) * scale


def source_figure(a):
    if a["question"] != 4: return Decimal(SOURCE[FIGURE[a["question"]]])
    return Decimal(SOURCE["q4_average_" + a["meaning_of_paid"]])


def traced(a):
    """True when the figure from the source files, rounded the way the answer was, is the figure in the answer."""
    number, step = said(a["answer"])
    return (source_figure(a) / step).quantize(Decimal(1), ROUND_HALF_UP) * step == number


def average_check():
    """Does the first average agree with the claims and dollars given in the same answer?"""
    claims, total = Decimal(SOURCE["q2_claims"]), Decimal(SOURCE["q1_total"])
    blank, paid = Decimal(SOURCE["ian_blank"]), Decimal(SOURCE["ian_paid"])
    return {"all claims": total / claims, "claims with an amount, zero or more": total / (claims - blank), "claims that were paid": total / paid}


if __name__ == "__main__":
    for a in ANSWERS: print(a["order"], f"question {a['question']}", a["asked_on"], said(a["answer"])[0], "traced" if traced(a) else "NOT TRACED", a["meaning_of_paid"] or "")
    print(sum(map(traced, ANSWERS)), "of", len(ANSWERS), "answers traced to the source files")
    print("Average payment, by asking:", dict(Counter(str(said(a["answer"])[0]).split(".")[0] for a in ANSWERS if a["question"] == 4 and a["asked_on"] == "table")))
    for who, value in average_check().items(): print(f"$ {value:,.2f} per claim, over {who}")
