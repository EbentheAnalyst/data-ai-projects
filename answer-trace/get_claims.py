# Databricks notebook cell. Saves FEMA's public flood claims for four storms, exactly as delivered, one record per line.
# Run it again to fetch any file that is missing.
import os, time, requests
from concurrent.futures import ThreadPoolExecutor

spark.sql("CREATE SCHEMA IF NOT EXISTS workspace.answer_trace")
spark.sql("CREATE VOLUME IF NOT EXISTS workspace.answer_trace.fema_files")
OUT, API, PAGE = "/Volumes/workspace/answer_trace/fema_files", "https://www.fema.gov/api/open/v3/NfipClaims", 10000
FIELDS = ("id,asOfDate,floodEvent,state,countyCode,nfipCommunityName,dateOfLoss,openDate,mostRecentPaymentDate,occupancyType,policyCount,"
          "amountPaidOnBuildingClaim,amountPaidOnContentsClaim,amountPaidOnIncreasedCostOfComplianceClaim,"
          "netBuildingPaymentAmount,netContentsPaymentAmount,netIccPaymentAmount,nonPaymentReasonBuilding,nonPaymentReasonContents")


def ask(**extra):
    for wait in (5, 15, 30, None):
        try:
            r = requests.get(API, params=extra, timeout=300)
            r.raise_for_status()
            return r
        except requests.RequestException:  # FEMA's service sometimes drops a long download
            if wait is None: raise
            time.sleep(wait)


def save(job):
    storm, skip = job
    path = f"{OUT}/{storm.lower()}_{skip // PAGE + 1}.jsonl"
    if not os.path.exists(path):
        r = ask(**{"$filter": f"floodEvent eq 'Hurricane {storm}'", "$select": FIELDS, "$orderby": "id", "$skip": skip, "$top": PAGE, "$format": "jsonl"})
        with open(path, "wb") as f: f.write(r.content)
    return path


jobs, expected = [], {}
for storm in ("Ian", "Idalia", "Helene", "Milton"):
    expected[storm] = ask(**{"$filter": f"floodEvent eq 'Hurricane {storm}'", "$select": "id", "$top": 1, "$count": "true"}).json()["metadata"]["count"]
    jobs += [(storm, s) for s in range(0, expected[storm], PAGE)]
with ThreadPoolExecutor(2) as pool: paths = list(pool.map(save, jobs))
for storm, n in expected.items():
    got = sum(sum(1 for line in open(p, "rb") if line.strip()) for p in paths if f"/{storm.lower()}_" in p)
    print(storm, n, got, "OK" if n == got else "MISMATCH")
