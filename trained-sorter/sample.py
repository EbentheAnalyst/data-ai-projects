"""Downloads public complaints from the CFPB, cleans them and picks the ones the AI will sort. Same picks every time."""
import hashlib
import re
import zipfile
from pathlib import Path
from urllib.request import urlretrieve

import pandas as pd

SITE = "https://files.consumerfinance.gov/f/documents/"
FILES = [f"CCDB_Export_{x}.zip" for x in ("15_January_2026_through_February_2026", "16_March_2026", "17_April_2026", "18_May_2026", "19_June_2026", "20_July_2026")]
COLUMNS = {"Complaint ID": "complaint_id", "Date received": "received", "Product": "product", "Consumer complaint narrative": "story"}
TEAMS = {
    "Debt collection": "debt_collection",
    "Checking or savings account": "bank_account",
    "Credit card": "credit_card",
    "Money transfer, virtual currency, or money service": "money_transfer",
    "Mortgage": "mortgage",
    "Vehicle loan or lease": "vehicle_loan",
    "Credit reporting or other personal consumer reports": "credit_report",
    "Payday loan, title loan, personal loan, or advance loan": "personal_loan",
    "Student loan": "student_loan",
    "Prepaid card": "prepaid_card",
    "Debt or credit management": "debt_help",
}
LONGEST = 6000
SIZES = {"pilot": 60, "setting": 1000, "checking": 2000}


def load(folder):
    """Every complaint in the files that comes with a story."""
    folder, parts = Path(folder), []
    folder.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        if not (folder / name).exists():
            urlretrieve(SITE + name, folder / name)
        with zipfile.ZipFile(folder / name) as z:
            for d in pd.read_csv(z.open(name.replace(".zip", ".csv")), dtype=str, usecols=list(COLUMNS), chunksize=100_000, keep_default_na=False):
                parts.append(d[d["Consumer complaint narrative"].str.strip() != ""])
    return pd.concat(parts, ignore_index=True).rename(columns=COLUMNS)


def clean(d):
    """One row per complaint and no copied stories. Many people send the same template, so a shared opening counts as a copy."""
    d = d.drop_duplicates("complaint_id").copy()
    d["story"] = d.story.str.replace(r"\s+", " ", regex=True).str.strip()
    d["received"] = pd.to_datetime(d.received)
    d["team"] = d["product"].map(TEAMS)
    d = d[d.team.notna()].sort_values(["received", "complaint_id"])
    letters = d.story.map(lambda s: re.sub(r"[^a-z]+", "", s.lower().replace("xx", "")))
    d = d[(letters.str.len() >= 100) & ~letters.str[:150].duplicated()]
    return d.assign(story=d.story.str[:LONGEST])


def pick(d):
    """Set the limit on complaints from January to April. Check it on complaints from May to July, which came later."""
    order = d.complaint_id.map(lambda i: hashlib.md5(f"not-sure-{i}".encode()).hexdigest())
    d = d.assign(order=order).sort_values("order")
    early, late = d[d.received < "2026-05"], d[d.received >= "2026-05"]
    n, m = SIZES["pilot"], SIZES["setting"]
    parts = {"pilot": early[:n], "setting": early[n:n + m], "checking": late[:SIZES["checking"]]}
    return pd.concat([p.assign(part=k, place=range(1, len(p) + 1)) for k, p in parts.items()])[["complaint_id", "received", "team", "part", "place", "story"]].reset_index(drop=True)
