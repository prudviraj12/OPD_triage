from time import perf_counter

import joblib

from ml.data_processing.official_data import ROOT, read, require
from ml.models.predictor import Predictor
from ml.data_processing.splits import data, split

DIR = ROOT / "ml/saved_models/hybrid"
DIR.mkdir(exist_ok=True, parents=True)


def cached(name, frame, fn):
    path = DIR / (name + ".joblib")
    key = joblib.hash(frame)
    if path.exists():
        old, value, seconds = joblib.load(path)
        require(key == old, "Stale checkpoint " + name)
        return value, seconds
    start = perf_counter()
    value = fn()
    seconds = perf_counter() - start
    tmp = path.with_suffix(".tmp")
    joblib.dump((key, value, seconds), tmp)
    tmp.replace(path)
    print(name, seconds, flush=True)
    return value, seconds


def heads(f, day):
    train = split(f, day)
    model, t = cached(
        "heads" + str(day),
        train,
        lambda: Predictor(read("red_flag_codes").code).fit(train),
    )
    model.emergency_threshold = 0.12
    model.flag_threshold = 0.4
    return model, t


if __name__ == "__main__":
    frame = data()
    for day in (23, 27):
        heads(frame, day)
