"""Reconstruct only the historical binary head for PR analysis."""

import numpy as np

from ml.data_processing.official_data import INPUT, read
from ml.models.predictor import Predictor, linear
from ml.safety.vital_validation import clean
from .text import OUT


def reference(frame, b):
    path = OUT / "lr-probabilities.npy"
    if not path.exists():
        model = Predictor(read("red_flag_codes").code)

        def matrix(df, fit):
            rows = df[INPUT].to_dict("records")
            return model.matrix(rows, list(map(clean, rows)), fit)

        head = linear().fit(matrix(frame[:b], True), frame[:b].true_emergency)
        np.save(path, head.predict_proba(matrix(frame[b:], False))[:, 1])
    return np.load(path)
