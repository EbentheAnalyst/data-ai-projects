"""Runs in a Databricks notebook: sends each message to Genie One through its API (Beta) and keeps the reply."""
import json
import time

import requests
from databricks.sdk import WorkspaceClient

import breaks
import messages

w = WorkspaceClient()
API = f"{w.config.host.rstrip('/')}/api/2.0/genie/one"


def ask(text):
    """One question in a new conversation. Returns the finished response."""
    with requests.post(f"{API}/responses", headers=w.config.authenticate(), json={"input": text}, stream=True, timeout=120) as sent:
        sent.raise_for_status()
        for line in sent.iter_lines(decode_unicode=True):
            if line and line.startswith("data:{"):
                event = json.loads(line[5:])
                if event.get("type") == "response.created":
                    ids = event["response"]
                    break
    url = f"{API}/conversations/{ids['conversation_id']}/responses/{ids['id']}"
    for _ in range(300):
        time.sleep(4)
        got = requests.get(url, headers=w.config.authenticate(), timeout=60)
        if got.status_code == 200 and got.json()["status"] != "in_progress":
            return got.json()
    return {"status": "timeout", "output": []}


def final_answer(response):
    return "\n\n".join(part.get("text", "") for item in response.get("output", []) if item.get("phase") == "final_answer"
                       for part in item.get("content", []))


def ask_about(run):
    """run: what the shop's job did, as returned by in_databricks.run."""
    name = run["shop"]
    started = time.time()
    tries = 0
    while True:
        tries += 1
        try:
            response = ask(messages.message(name, breaks.SHOPS[name], run))
        except Exception as e:
            response = {"status": f"error: {type(e).__name__} {str(e)[:200]}"}
        reply = final_answer(response)
        if reply or tries == 3:
            return {"shop": name, "status": response["status"], "tries": tries, "seconds": round(time.time() - started), "reply": reply}
        time.sleep(20)
