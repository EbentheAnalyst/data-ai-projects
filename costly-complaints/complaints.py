"""Loads and cleans the complaints, and holds the models that work without generative AI."""
import re

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from lightgbm import LGBMClassifier
from scipy.sparse import hstack
from scipy.special import logit
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import OneHotEncoder

SEED = 7
PAID = "Closed with monetary relief"
CLOSED = [PAID, "Closed with non-monetary relief", "Closed with explanation"]
# Known on the day the complaint arrives. Everything the company adds later (public response, timeliness, dispute) is left out.
FORM = ["product", "sub_product", "issue", "sub_issue", "company", "state", "tags"]


def snake(name):
    return re.sub(r"\W+", "_", name.strip().lower()).strip("_")


def clean(raw):
    """Standard names, one row per complaint, a story, a final answer from the company, and no repeated stories."""
    d = raw.rename(columns=snake).rename(columns={"consumer_complaint_narrative": "story", "company_response_to_consumer": "response"})
    steps = [("rows in the files", len(d))]
    def keep(what, mask):
        nonlocal d
        d = d[mask]
        steps.append((what, len(d)))
    keep("one row per complaint number", ~d.complaint_id.duplicated())
    keep("has a story", d.story.fillna("").str.strip().str.len() > 0)
    keep("the company gave a final answer", d.response.isin(CLOSED))
    d = d.assign(story=d.story.str.replace(r"\s+", " ", regex=True).str.strip(), received=pd.to_datetime(d.date_received))
    d = d.sort_values(["received", "complaint_id"])
    keep("not a copy of an earlier story", ~d.story.str.lower().str.replace(r"[^a-z]+", "", regex=True).duplicated())
    d[FORM] = d[FORM].fillna("none").astype(str)
    return d.assign(paid=(d.response == PAID).astype(int)).reset_index(drop=True), steps


def cues(d):
    """What simple rules can pull out of a story without generative AI: dollar amounts, length and tone."""
    money = d.story.str.findall(r"\{?\$\s?([\d,]+(?:\.\d+)?)\}?").map(lambda a: [float(x.replace(",", "")) for x in a if x.strip(",")])
    n, letters = d.story.str.len(), d.story.str.count(r"[A-Za-z]").clip(lower=1)
    return pd.DataFrame({"largest_amount": np.log1p(money.map(lambda a: max(a, default=0))), "smallest_amount": np.log1p(money.map(lambda a: min(a, default=0))),
        "amounts": money.map(len), "length": np.log(n), "capitals": d.story.str.count(r"[A-WYZ]") / letters, "exclamations": d.story.str.count("!")}, index=d.index)


class Form:
    """The complaint form only: product, issue, company, state."""

    def fit(self, d, y):
        self.levels = {f: d[f].value_counts().loc[lambda n: n >= 20].index for f in FORM}
        self.model = LGBMClassifier(n_estimators=250, learning_rate=0.05, num_leaves=15, min_child_samples=100, cat_smooth=50, random_state=SEED, n_jobs=4, verbose=-1)
        self.model.fit(self.table(d), y)
        return self

    def table(self, d):
        return pd.DataFrame({f: pd.Categorical(d[f], categories=self.levels[f]) for f in FORM}, index=d.index)

    def predict(self, d):
        return self.model.predict_proba(self.table(d))[:, 1]


class Words:
    """The form plus every word and two-word phrase in the story."""

    def fit(self, d, y):
        self.form = OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=20).fit(d[FORM])
        self.words = TfidfVectorizer(ngram_range=(1, 2), min_df=min(10, 1 + len(d) // 200), max_features=150_000, sublinear_tf=True, dtype=np.float32).fit(d.story)
        self.model = LogisticRegression(alpha=3.0, max_iter=300, tol=1e-3).fit(self.table(d), y)
        return self

    def table(self, d):
        return hstack([self.form.transform(d[FORM]), self.words.transform(d.story)]).tocsr()

    def predict(self, d):
        return self.model.predict_proba(self.table(d))[:, 1]


class Full(Form):
    """The strongest model here without generative AI: form, words and simple cues combined by boosted trees."""

    def fit(self, d, y):
        y = np.asarray(y)
        folds = list(StratifiedKFold(3, shuffle=True, random_state=SEED).split(d, y))
        *parts, self.words = Parallel(4)(delayed(Words().fit)(d.iloc[a], y[a]) for a in [a for a, _ in folds] + [np.arange(len(d))])
        self.held = np.zeros(len(d))
        for part, (_, b) in zip(parts, folds):
            self.held[b] = logit(part.predict(d.iloc[b]))
        super().fit(d, y)
        self.held = None
        return self

    def table(self, d):
        words = self.held if self.held is not None else logit(self.words.predict(d))
        return super().table(d).join(cues(d)).assign(words=words)


def scores(y, p, share=0.2):
    """AUC, average precision, and what a team finds if it reads only the top `share` of complaints."""
    y, p = np.asarray(y), np.asarray(p)
    top = np.argsort(-p, kind="stable")[: round(share * len(y))]
    return {"auc": float(roc_auc_score(y, p)), "average_precision": float(average_precision_score(y, p)),
            "recall_top": float(y[top].sum() / y.sum()), "precision_top": float(y[top].mean())}
