"""Chooses the model's settings on the setting group. The checking complaints are never opened here. Run: python tune.py"""
import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from sample import clean, load
from train import split, words

if __name__ == "__main__":
    train, new = split(clean(load("/tmp/cfpb")))
    s = new[new.part == "setting"]
    letters = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=5, max_features=200_000, sublinear_tf=True, dtype=np.float32)
    made = {name: (v.fit_transform(train.story), v.transform(s.story)) for name, v in (("words", words()), ("letters", letters))}
    made["words and letters"] = tuple(hstack([made["words"][i], made["letters"][i]]).tocsr() for i in (0, 1))
    for name in ("words", "words and letters"):
        for strength in (1, 3, 10):
            m = LogisticRegression(C=strength, max_iter=150, tol=1e-3).fit(made[name][0], train.team)
            print(name, strength, "wrong:", int((m.predict(made[name][1]) != s.team).sum()), "of", len(s))
