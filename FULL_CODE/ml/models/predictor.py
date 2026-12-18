"""The H1 predictor: one sparse feature space shared by the level, department,
emergency and red-flag classifiers. Saved artifacts unpickle this class as
``ml.h1_model.Predictor``; that compatibility path is kept in ml/h1_model.py."""

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression, SGDClassifier
from sklearn.multiclass import OneVsRestClassifier

from ..features.feature_engineering import features
from ..safety.vital_validation import clean


def linear():
    return LogisticRegression(
        C=9, solver="liblinear", dual=True, random_state=42, max_iter=250
    )


class Predictor:
    def __init__(self, codes, family="logistic"):
        self.family = family
        self.codes = list(codes)
        self.char = TfidfVectorizer(
            analyzer="char",
            ngram_range=(2, 5),
            min_df=2,
            sublinear_tf=True,
            max_features=75000,
        )
        self.word = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
        self.structured = DictVectorizer()
        self.emergency_threshold = 0.16
        self.flag_threshold = 0.25

    def matrix(self, rows, audits, fit=False):
        text, attrs = zip(*(features(r, a) for r, a in zip(rows, audits)))
        fn = "fit_transform" if fit else "transform"
        return hstack(
            [
                getattr(self.char, fn)(text) * 3,
                getattr(self.word, fn)(text) * 2,
                getattr(self.structured, fn)(attrs) * 0.6,
            ],
            format="csr",
        )

    def fit(self, frame):
        rows = frame.to_dict("records")
        x = self.matrix(rows, [clean(r) for r in rows], fit=True)
        classifier = (
            linear()
            if self.family == "logistic"
            else SGDClassifier(
                loss="log_loss", alpha=0.00002, random_state=42, max_iter=2000, tol=1e-5
            )
        )
        self.level = OneVsRestClassifier(classifier).fit(x, frame.triage_level)
        self.department = OneVsRestClassifier(classifier).fit(x, frame.department)
        from sklearn.base import clone

        self.emergency = clone(classifier).fit(x, frame.true_emergency)
        flags = [set(v.split(";")) for v in frame.red_flags]
        self.flags = OneVsRestClassifier(
            clone(classifier).set_params(class_weight="balanced")
        ).fit(
            x,
            np.array([[code in fs for code in self.codes] for fs in flags], dtype=int),
        )
        return self
