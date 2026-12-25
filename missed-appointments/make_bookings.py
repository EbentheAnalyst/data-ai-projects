"""Writes a benchmark clinic group: clients, bookings and the answer key. Run: python make_bookings.py out"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261224
CLINICS, CLIENTS = 12, 40_000
START, END = pd.Timestamp("2024-12-01"), pd.Timestamp("2026-11-30")
PILOT = (pd.Timestamp("2026-03-02"), pd.Timestamp("2026-05-31"))
SERVICES = pd.DataFrame(
    [("Follow-up", 15, 60, .34), ("Check-up", 30, 110, .26), ("Physiotherapy", 45, 95, .17),
     ("Dental cleaning", 45, 150, .13), ("Imaging", 30, 210, .06), ("Minor procedure", 60, 380, .04)],
    columns=["service", "minutes", "price", "share"])

sigmoid = lambda x: 1 / (1 + np.exp(-x))


def make(seed=SEED):
    r = np.random.default_rng(seed)
    # Neighbourhoods 1 to 10 of 30 are harder to travel from.
    clients = pd.DataFrame({"client_id": np.arange(1, CLIENTS + 1), "clinic_id": r.integers(1, CLINICS + 1, CLIENTS),
                            "neighbourhood": r.integers(1, 31, CLIENTS), "age": np.clip(r.normal(46, 20, CLIENTS), 1, 95).astype(int)})
    hard = (clients.neighbourhood <= 10).to_numpy()
    clients["distance_km"] = np.round(r.gamma(2.2, 2.2, CLIENTS) + hard * r.gamma(2, 2.5, CLIENTS), 1)
    forgets = r.normal(0, .8, CLIENTS)                   # hidden: how easily this person forgets
    stuck = r.normal(0, .8, CLIENTS) + hard * .9         # hidden: how often something stops them from coming
    n = r.poisson(r.gamma(1.6, 2.6, CLIENTS))
    i = np.repeat(np.arange(CLIENTS), n)
    b = clients.iloc[i].reset_index(drop=True)
    m = len(b)
    days = pd.bdate_range(START, END)
    b["visit_date"] = days[r.integers(0, len(days), m)]
    b = b.assign(_i=i).drop_duplicates(["client_id", "visit_date"])
    i, m = b.pop("_i").to_numpy(), len(b)
    b["hour"] = r.choice(np.arange(8, 18), m, p=np.array([10, 13, 13, 12, 7, 8, 11, 11, 9, 6]) / 100)
    k = r.choice(len(SERVICES), m, p=SERVICES.share)
    for c in ("service", "minutes", "price"): b[c] = SERVICES[c].to_numpy()[k]
    b["days_ahead"] = np.minimum(np.round(r.gamma(1.1, 15, m)).astype(int) + 4, 120)
    b["booked_online"] = r.random(m) < .45
    b["confirmed"] = r.random(m) < sigmoid(.35 - .55 * forgets[i] - .25 * stuck[i])   # answered the text message
    early = b.hour.to_numpy() <= 9
    p_forget = sigmoid(-4.35 + .55 * np.log(b.days_ahead.to_numpy()) + forgets[i] - 1.1 * b.confirmed + .25 * b.booked_online).to_numpy()
    p_stuck = sigmoid(-3.55 + stuck[i] + .05 * b.distance_km + .35 * early - .3 * b.confirmed - .006 * (b.age - 46)).to_numpy()
    forgot, blocked = r.random(m) < p_forget, r.random(m) < p_stuck
    # What a call would do: a conversation, a voicemail or nothing.
    u = r.random(m)
    helps = np.select([u < .55, u < .85], [1.0, .45], 0.0)
    v, w = r.random(m), r.random(m)
    still_forgets = forgot & ~(v < .42 * helps)
    comes_anyway, moves = blocked & (w < .10 * helps), blocked & (w >= .10 * helps) & (w < .26 * helps)
    no_call = np.where(forgot | blocked, "missed", "came")
    call = np.where(blocked & moves, "moved in time", np.where((blocked & ~comes_anyway) | still_forgets, "missed", "came"))
    b["outcome_no_call"], b["outcome_call"] = no_call, call
    pf, ps = p_forget, p_stuck
    h = .55 + .30 * .45
    miss_call = 1 - (1 - pf * (1 - .42 * h)) * (1 - ps * (1 - .10 * h))
    moved = ps * .16 * h
    b["true_risk"] = 1 - (1 - pf) * (1 - ps)
    b["true_kept"] = b.true_risk - miss_call              # extra visits a call is expected to bring
    b["true_moved"] = moved
    b = b.sort_values(["visit_date", "clinic_id", "hour", "client_id"], kind="stable").reset_index(drop=True)
    b.insert(0, "booking_id", np.arange(1, m + 1))
    pilot = b.visit_date.between(*PILOT)
    b["called"] = pilot & (np.random.default_rng(seed + 1).random(m) < .5)
    b["outcome"] = np.where(b.called, b.outcome_call, b.outcome_no_call)
    key = b[["booking_id", "outcome_no_call", "outcome_call", "true_risk", "true_kept", "true_moved"]].round(5)
    bookings = b[["booking_id", "client_id", "clinic_id", "visit_date", "hour", "service", "minutes", "price", "days_ahead",
                  "booked_online", "confirmed", "called", "outcome"]]
    return clients, bookings, key


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "out")
    out.mkdir(parents=True, exist_ok=True)
    clients, bookings, key = make()
    clients.to_parquet(out / "clients.parquet", index=False)
    bookings.assign(visit_date=bookings.visit_date.dt.date).to_parquet(out / "bookings.parquet", index=False)
    key.to_parquet(out / "answer_key.parquet", index=False)
    print(f"{len(clients):,} clients, {len(bookings):,} bookings, {(key.outcome_no_call == 'missed').mean():.1%} missed without calls")
