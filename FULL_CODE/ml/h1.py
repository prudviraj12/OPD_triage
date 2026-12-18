"""Command line for the active H1 pipeline: prepare, baseline, train, evaluate, predict, validate, simulate.

Run from FULL_CODE as ``python -m ml.h1 <command>``; the Windows batch files wrap these commands.
The implementation lives in the ml packages imported below. The names are re-exported here so
existing callers of ``ml.h1`` keep working.
"""

import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from .data_processing.official_data import (
    MODEL,
    PACK,
    REPORT,
    SUB,
    labelled,
    prepare,
    read,
)
from .evaluation.evaluate import baseline, evaluate_original
from .evaluation.metrics import module, score
from .evaluation.submission import validate
from .inference.model_loader import load_original_lr
from .inference.predictor import predict
from .training.train import train

__all__ = [
    "REPORT", "baseline", "evaluate_original", "main", "module", "predict", "score", "train", "validate",
]


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "command",
        choices=[
            "prepare",
            "baseline",
            "train",
            "evaluate",
            "predict",
            "validate",
            "simulate",
            "reproduce",
        ],
    )
    cmd = p.parse_args().command
    if cmd == "prepare":
        print(prepare())
    elif cmd == "baseline":
        prepare()
        frame = labelled()
        print(json.dumps(score(frame, baseline(frame), "baseline-full"), indent=2))
    elif cmd == "train":
        train()
    elif cmd == "evaluate":
        scorer = module(PACK / "evaluate.py")
        result = evaluate_original()
        scorer.report(result)
        print(f"Emergency precision {result['emergency_precision']:.2%}, strict recall {result['strict_recall']:.2%}")
    elif cmd == "predict":
        if not MODEL.exists():
            raise SystemExit(f"Restore the finalized Original Logistic Regression artifact at {MODEL}.")
        SUB.parent.mkdir(exist_ok=True)
        frame = predict(read("intake_test"), load_original_lr(MODEL))
        with NamedTemporaryFile(dir=SUB.parent, suffix=".tmp", delete=False) as temp:
            path = Path(temp.name)
        try:
            frame.to_csv(path, index=False)
            validate(path)
            path.replace(SUB)
        finally:
            path.unlink(missing_ok=True)
    elif cmd == "reproduce":
        from .training.reproduce import reproduce

        reproduce()
    elif cmd == "simulate":
        from simulation.wait_time_analysis import simulate

        simulate()
    else:
        validate()


if __name__ == "__main__":
    main()
