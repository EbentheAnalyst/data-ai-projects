"""The same project without Databricks, as a second opinion. Run: python make_bookings.py out, then python local_check.py out"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import decide


def ranges(s, key, draws=4000):
    """How much of the result could be luck: resample the test days and look at the spread."""
    k = s[["booking_id"]].merge(key, on="booking_id")
    p = s.price.to_numpy()
    gain = decide.worth(k.outcome_call.to_numpy(), p) - decide.worth(k.outcome_no_call.to_numpy(), p) - decide.CALL_COST
    riskiest = (s.groupby(["clinic_id", "visit_date"]).risk.rank(ascending=False, method="first") <= decide.CALLS).to_numpy()
    day = {n: pd.Series(np.where(on, gain, 0)).groupby(s.visit_date.to_numpy()).sum().to_numpy() for n, on in (("risk", riskiest), ("pays", (s.gain > decide.CALL_COST).to_numpy()))}
    pick = np.random.default_rng(1).integers(0, len(day["pays"]), (draws, len(day["pays"])))
    ahead = (day["pays"] - day["risk"])[pick].sum(1)
    return {**{n: np.percentile(v[pick].sum(1), [2.5, 97.5]).round().tolist() for n, v in day.items()}, "pays_ahead_of_risk": float((ahead > 0).mean())}


def if_some_comes_back(s, key, shares=(0, .25, .5)):
    """The main result counts a missed visit as worth nothing. Here part of its value returns anyway, through a new booking or a walk-in."""
    k = s[["booking_id"]].merge(key, on="booking_id")
    p = s.price.to_numpy()
    gain = decide.worth(k.outcome_call.to_numpy(), p) - decide.worth(k.outcome_no_call.to_numpy(), p)
    riskiest = (s.groupby(["clinic_id", "visit_date"]).risk.rank(ascending=False, method="first") <= decide.CALLS).to_numpy()
    out = {}
    for share in shares:
        pays = (s.gain * (1 - share) > decide.CALL_COST).to_numpy()
        net = gain * (1 - share) - decide.CALL_COST
        out[str(share)] = {"calls": int(pays.sum()), "pays": round(float(net[pays].sum())), "risk": round(float(net[riskiest].sum())), "everyone": round(float(net.sum()))}
    return out


def main(folder, span=decide.TEST):
    clients, bookings, key = (pd.read_parquet(Path(folder) / f"{n}.parquet") for n in ("clients", "bookings", "answer_key"))
    d = decide.add_features(bookings, clients)
    models = decide.train(d)
    s = decide.score(models, decide.between(d, span)).reset_index(drop=True)
    return {**decide.report(s, key, models), "ranges": ranges(s, key), "if_some_comes_back": if_some_comes_back(s, key)}


if __name__ == "__main__":
    out = main(sys.argv[1] if len(sys.argv) > 1 else "out")
    Path("results").mkdir(exist_ok=True)
    Path("results/local.json").write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps({"choices": out["choices"], "ranges": out["ranges"], "if_some_comes_back": out["if_some_comes_back"]}, indent=1))
