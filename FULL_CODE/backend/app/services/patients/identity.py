"""Returning-patient identity verification.

A nurse confirms identity with the patient ID plus date of birth. Records created before
date of birth was collected fall back to an exact (normalised) name match, which the
response flags as weaker. A successful check issues a short-lived token bound to the
patient and the nurse; history autofill and emergency reconciliation require it.
"""
import unicodedata
from datetime import date

from fastapi import HTTPException
from itsdangerous import BadSignature, URLSafeTimedSerializer

from backend.app.models import Patient

TOKEN_SECONDS = 15 * 60
METHODS = {"verbal": "Verbal confirmation by patient", "id_card": "Identity document checked",
           "family": "Confirmed by accompanying family member", "staff_known": "Known to staff"}


def normalise_name(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def _serializer(secret: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(secret, salt="opd-identity-verification")


def verify(secret: str, patient: Patient, nurse_id: int, date_of_birth: date | None, name: str) -> dict:
    if patient.identity_status != "registered":
        raise HTTPException(409, "This record is not a registered patient identity.")
    if patient.date_of_birth is not None:
        if date_of_birth is None or date_of_birth != patient.date_of_birth:
            raise HTTPException(403, "The identity details do not match this patient record.")
        basis = "date_of_birth"
    else:
        if not name or normalise_name(name) != normalise_name(patient.name):
            raise HTTPException(403, "The identity details do not match this patient record.")
        basis = "name_only"
    token = _serializer(secret).dumps({"p": patient.code, "n": nurse_id})
    return {"verification": token, "basis": basis, "expires_in": TOKEN_SECONDS}


def require(secret: str, token: str | None, patient_code: str, nurse_id: int) -> None:
    if not token:
        raise HTTPException(403, "Verify the patient's identity before using their history.")
    try:
        payload = _serializer(secret).loads(token, max_age=TOKEN_SECONDS)
    except BadSignature:
        raise HTTPException(403, "Identity verification expired. Verify the patient again.") from None
    if payload.get("p") != patient_code.upper() or payload.get("n") != nurse_id:
        raise HTTPException(403, "This identity verification belongs to a different patient or staff member.")
