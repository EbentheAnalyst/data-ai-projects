"""Why people miss visits, in the words staff wrote down, and how far a simple model gets on real records.

Data: Salazar and others, "Medical Appointments No-Show", Mendeley Data, 2023, doi:10.17632/wm6w2fvkfj.1, CC BY 4.0.
Download medical-appointments-no-show-en.csv from https://data.mendeley.com/datasets/wm6w2fvkfj/1 and run: python real_records.py path/to/file.csv
Only totals are written. The file has birth dates and no client number, and this script doesn't try to follow one person."""
import json
import re
import sys
from pathlib import Path

import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.metrics import roc_auc_score

# The notes are in Portuguese. In the published file every "não" (no, not) was turned into "yes", so "yes vem" means "isn't coming".
# The first match wins. Notes about not answering, giving up or simply letting the clinic know go to "other".
KINDS = [
    ("cancelled_by_clinic", r"cancelado atendimento|cancelada agenda|consulta cancelada|especialista de f|profissional de f|paralisa|3 prof"),
    ("moved", r"desmarc|remarc|reagend|mudou (data|hor)|troca de hor|altera\w+ de hor|mudan\w+ de hor|transfer|trasnf|mudar para|volta em|vem só"),
    ("transport", r"transporte|carro|carona|gasolina|passagem|[ôo]nibus|pneu|\bmoto\b|tr[âa]nsito|locomo|bicicleta|traze-la|quem trag|quem troux|pode trazer|conseguir trazer|pode levar|chuva|chove|mau tempo|lama"),
    ("health", r"doen|grip|febr|atestado|covid|resfri|virose|v[íi]rus|viral|vacina|hospital|intern|cirurgi|\bdor|diarr|v[ôo]mit|tosse|conju|exame|m[ée]dic|convuls|quarentena|isolamento|dent|odonto|gargan|amidal"
               r"|tontura|\bmal\b|passou mal|ruim|machuc|caiu|crise|n[áa]usea|enjoad|dengue|\buti\b|press[ãa]o alta|\bconsulta\b|sonol|saliv|procedimento|surto|c[óo]lica|depress|infec|inchad|indispost|botox"
               r"|[óo]rtese|pr[óo]tese|v[áa]lvula|acidente|fratur|mordida|bebê|agitado|especialista|per[íi]cia|vacinar"),
    ("other_plans", r"compromisso|viaj|viagem|escola|aula|trabalho|evento|curso|falec|morte|vel[óo]rio|terapia marcada|prova|anivers|banco de horas|emprego|audi[êe]ncia|particular|na br|municipio"),
]


def kind(note):
    return next((k for k, p in KINDS if re.search(p, note)), "other")


def main(path):
    d = pd.read_csv(path)
    d["missed"] = d.no_show.eq("yes")
    d["date"] = pd.to_datetime(d.appointment_date, format="%d/%m/%Y")
    miss = d[d.missed]
    notes = miss.no_show_reason.dropna().str.strip().str.lower()
    kinds = notes.map(kind)
    # The same absence is often written once for each therapy that day. Counting each once checks that this doesn't change the picture.
    once = miss.loc[notes.index].assign(kind=kinds).drop_duplicates(["appointment_date", "date_of_birth", "city", "entry_service_date", "no_show_reason"]).kind
    out = {"appointments": len(d), "from": str(d.date.min().date()), "to": str(d.date.max().date()), "missed": int(d.missed.sum()), "missed_rate": round(d.missed.mean(), 4),
           "missed_by_year": d.groupby("appointment_year").missed.mean().round(4).to_dict(), "with_a_note": len(notes), "kinds": kinds.value_counts().to_dict(),
           "kinds_counted_once": {"notes": len(once), **once.value_counts(normalize=True).round(4).to_dict()},
           "say_forgot": int(notes.str.contains(r"esque[cç]|lembr").sum())}
    wet = d.rain_intensity.ne("no_rain")
    out["missed_rain"], out["missed_no_rain"] = round(d.missed[wet].mean(), 4), round(d.missed[~wet].mean(), 4)
    # A model with only what the file holds before the day: no history of earlier visits, because there is no client number.
    x = pd.DataFrame({"hour": d.appointment_time.str[:2].astype(int), "weekday": d.date.dt.strftime("%w").astype(int), "month": d.date.dt.month, "age": d.age, "companion": d.patient_needs_companion})
    for c in ("specialty", "gender", "disability", "city"): x[c] = d[c].astype("category").cat.codes
    a, b = d.date < "2019-01-01", d.date.dt.year == 2019
    m = LGBMClassifier(n_estimators=150, learning_rate=.03, num_leaves=12, min_child_samples=200, random_state=7, verbose=-1).fit(x[a], d.missed[a])
    out["model_2019_auc"] = round(roc_auc_score(d.missed[b], m.predict_proba(x[b])[:, 1]), 4)
    Path("results").mkdir(exist_ok=True)
    Path("results/real_records.json").write_text(json.dumps(out, indent=1, default=int))
    print(json.dumps(out, indent=1, default=int))
    return kinds, notes


if __name__ == "__main__":
    main(sys.argv[1])
