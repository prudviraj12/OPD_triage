"""Compatibility module. Saved controlled-experiment artifacts unpickle
``ml.controlled_flags.Detector``; the code lives in ``ml.experiments.controlled.controlled_flags``."""

from .experiments.controlled.controlled_flags import *  # noqa: F401,F403
from .experiments.controlled.controlled_flags import Detector

__all__ = ["Detector"]
