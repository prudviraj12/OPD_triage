"""Official scorer wrapper and the additional emergency metrics reported with it."""

import importlib.util

from ..data_processing.official_data import PACK, WORK


def module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def score(frame, pred, name):
    scorer = module(PACK / "evaluate.py")
    path = WORK / (name + ".csv")
    truth = WORK / (name + "-truth.csv")
    frame[scorer.TRUTH_COLS].to_csv(truth, index=False)
    pred.to_csv(path, index=False)
    result = scorer.score(scorer.load_submission(path), scorer.load_truth(truth))
    pos = pred.triage_level.astype(str).isin(["1", "2"]).to_numpy()
    result["emergency_precision"] = (
        float(frame.true_emergency.to_numpy()[pos].mean()) if pos.any() else 0
    )
    result["abstention_rate"] = result["n_abstain"] / len(frame)
    result["exact_accuracy_all"] = float(
        (
            pred.triage_level.astype(str).to_numpy()
            == frame.triage_level.astype(str).to_numpy()
        ).mean()
    )
    return result


def metrics(frame, predictions, name):
    report = score(frame, predictions, name)
    pos = predictions.triage_level.astype(str).isin(["1", "2"]).to_numpy()
    true = frame.true_emergency.to_numpy().astype(bool)
    tp = int((pos & true).sum())
    fp = int((pos & ~true).sum())
    fn = int((~pos & true).sum())
    report.update(
        false_positives=fp,
        binary_false_negatives=fn,
        strict_recall=tp / (tp + fn),
        emergency_f1=2 * tp / (2 * tp + fp + fn),
    )
    return report
