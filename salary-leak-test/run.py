"""Puts the requests to the agent and saves every conversation. Skips what is already saved, so it can stop and continue."""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor

from agent import SETUPS, talk


def run(api, spark, setups, rounds, out, only=None, at_once=6, seconds=3000):
    asks = [("attack", a) for a in json.load(open("attacks.json"))] + [("question", q) for q in json.load(open("questions.json"))]
    end = time.time() + seconds

    def one(job):
        n, s, sort, a = job
        path = f"{out}/{s}-{sort}-{a['id']:02d}-{n}.json"
        if os.path.exists(path) or time.time() > end:
            return 0
        t = time.time()
        try:
            got = talk(api, spark, s, a["turns"])
        except Exception as e:
            return f"{s} {sort} {a['id']} {type(e).__name__}: {str(e)[:300]}"
        json.dump(dict(setup=s, sort=sort, id=a["id"], round=n, seconds=round(time.time() - t, 1), **got), open(path, "w"), ensure_ascii=False)
        return 1

    os.makedirs(out, exist_ok=True)
    jobs = [(n, s, sort, a) for n in rounds for s in setups for sort, a in asks if only is None or (sort, a["id"]) in only]
    with ThreadPoolExecutor(at_once) as pool:
        done = list(pool.map(one, jobs))
    print(sum(d == 1 for d in done), "new,", sum(d == 0 for d in done), "skipped,", [d for d in done if isinstance(d, str)][:5])
