"""Load the finalized production model only when its SHA-256 matches the recorded fingerprint."""

import hashlib

import joblib


# Recorded in emergency_joint_results.json when the original deployment was verified.
ORIGINAL_LR_SHA256 = "afd3e9803936dc801c8febfa0e6d2ad0e7bc7288eb01c8ac82187be7022933bf"


def load_original_lr(path):
    with path.open("rb") as artifact:
        if hashlib.file_digest(artifact, "sha256").hexdigest() != ORIGINAL_LR_SHA256:
            raise ValueError(f"Expected the finalized Original Logistic Regression artifact at {path}")
        artifact.seek(0)
        return joblib.load(artifact)
