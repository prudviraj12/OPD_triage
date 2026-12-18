"""Supplied-baseline reproduction and the historical holdout benchmark (August 27-29)."""

import joblib

from ..data_processing.official_data import HYBRID_DIR, PACK, require
from ..data_processing.splits import data, split
from ..inference.predictor import predict
from .metrics import metrics, module


def baseline(frame):
    model = module(PACK / "baseline/baseline.py")
    return model.predict(frame.replace("", float("nan")).reset_index(drop=True))


def evaluate_original():
    frame = data()
    fit = split(frame, 27)
    hold = frame.loc[frame.arrival_ts >= "2026-08-27"]
    # Read the saved historical fit directly. The experiment cache trains on a miss.
    checkpoint = HYBRID_DIR / "heads27.joblib"
    if not checkpoint.is_file():
        raise SystemExit(f"Historical LR checkpoint missing at {checkpoint}. Run prepare_model.bat first.")
    fit_hash, model, _ = joblib.load(checkpoint)
    require(fit_hash == joblib.hash(fit), "Historical LR training frame mismatch")
    model.emergency_threshold, model.flag_threshold = 0.12, 0.40
    return metrics(hold, predict(hold, model), "original-lr-verification")
