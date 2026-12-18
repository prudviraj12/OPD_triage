"""Rebuild the finalized production model on a fresh clone.

The model file is not stored in Git. This refits the recorded production configuration (sparse
logistic regression, emergency threshold 0.12, red-flag threshold 0.40) on all 21,455 labelled
visits of the official package, exactly as the final step of ``training/train.py`` did, and keeps
the result only if its SHA-256 equals the pinned production fingerprint. An existing model file is
never overwritten, and the integrity check is never bypassed.

Usage (from FULL_CODE): ``prepare_model.bat`` or ``python -m ml.h1 reproduce``.
"""

import hashlib

import joblib

from ..data_processing.official_data import MODEL, labelled, prepare, read
from ..inference.model_loader import ORIGINAL_LR_SHA256, load_original_lr
from ..models.predictor import Predictor

# The configuration selected on August 23-26 and shipped in h1.joblib (see MODEL_TRAINING.md).
FAMILY, EMERGENCY_THRESHOLD, FLAG_THRESHOLD = "logistic", 0.12, 0.40
# scikit-learn's word vectorizer stores ``_stop_words_id = id(self.stop_words)``, a memory address of
# the fitting process that is used only for a consistency warning and never for predictions. Every
# learned parameter of a rebuild is identical to the production model; restoring this recorded
# bookkeeping value makes the rebuilt file byte-identical, so the unchanged SHA-256 check applies.
RECORDED_STOP_WORDS_ID = 140727865288192
# The production file was written before the code was split into packages and names its class by the
# compatibility path ``ml.h1_model.Predictor`` (the same class object, re-exported by ml/h1_model.py).
RECORDED_CLASS_MODULE = "ml.h1_model"


def sha256(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def reproduce():
    if MODEL.exists():
        load_original_lr(MODEL)  # raises if the existing file is not the fingerprinted model
        print(f"Production model present and verified: {MODEL}")
        return
    prepare()
    frame = labelled()
    model = Predictor(read("red_flag_codes").code, FAMILY).fit(frame)
    model.emergency_threshold, model.flag_threshold = EMERGENCY_THRESHOLD, FLAG_THRESHOLD
    if hasattr(model.word, "_stop_words_id"):
        model.word._stop_words_id = RECORDED_STOP_WORDS_ID
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    temp = MODEL.with_suffix(".rebuild.tmp")
    module = Predictor.__module__
    Predictor.__module__ = RECORDED_CLASS_MODULE
    try:
        joblib.dump(model, temp, compress=3)
    finally:
        Predictor.__module__ = module
    digest = sha256(temp)
    if digest != ORIGINAL_LR_SHA256:
        temp.unlink(missing_ok=True)
        raise SystemExit(
            "The rebuilt model does not match the production fingerprint "
            f"({digest[:12]} instead of {ORIGINAL_LR_SHA256[:12]}). Install the pinned versions "
            "from requirements/base.txt in a fresh virtual environment and run again. Nothing was written."
        )
    temp.replace(MODEL)
    load_original_lr(MODEL)
    print(f"Rebuilt the production model; SHA-256 matches the fingerprint: {MODEL}")
