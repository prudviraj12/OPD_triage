from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from itsdangerous import BadSignature, URLSafeTimedSerializer
from pydantic import Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.app.models import Department, User, Visit
from datetime import date

from pydantic import model_validator

from backend.app.schemas import IntakeInput, past_date
from backend.app.services.emergency.quick_registration import link_patient_visit
from backend.app.services.patients.visits import create_visit, register_patient
from backend.app.api.dependencies import Db

router = APIRouter(prefix="/api/check-in", tags=["Patient check-in"])
COOKIE = "opd_patient_visit"
ACTOR = "system.patient-intake"
MAX_AGE = 24 * 3600


class CheckIn(IntakeInput):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    date_of_birth: date | None = None

    @model_validator(mode="after")
    def check_birth_date(self):
        past_date(self.date_of_birth)
        return self



def session_key(request):
    token = request.cookies.get(COOKIE)
    if token:
        try:
            return URLSafeTimedSerializer(request.app.state.settings.secret, salt=COOKIE).loads(token, max_age=MAX_AGE)
        except BadSignature:
            pass
    return None


@router.post("/session", status_code=204)
def open_session(request: Request, response: Response):
    if not session_key(request):
        signed = URLSafeTimedSerializer(request.app.state.settings.secret, salt=COOKIE).dumps(str(uuid4()))
        response.set_cookie(COOKIE, signed, max_age=MAX_AGE, httponly=True, samesite="strict",
                            secure=request.app.state.settings.secure_cookie, path="/api/check-in")


@router.post("/forget", status_code=204)
def forget(response: Response):
    response.delete_cookie(COOKIE, path="/api/check-in", httponly=True, samesite="strict")


def receipt(db, visit):
    if not visit:
        return None
    department = db.get(Department, visit.department_id) if visit.department_id and visit.priority else None
    return {"token": f"OPD-{visit.id:05d}", "status": visit.status,
            "department": department.name if department else None}


@router.get("")
def my_visit(request: Request, db: Db):
    key = session_key(request)
    visit = db.scalar(select(Visit).where(Visit.creation_key == key)) if key else None
    return {"visit": receipt(db, visit)}


@router.post("", status_code=201)
def submit(data: CheckIn, request: Request, db: Db):
    key = session_key(request)
    if not key:
        raise HTTPException(401, "Enable cookies and submit the form again.")
    statement = select(Visit).where(Visit.creation_key == key)
    visit = db.scalar(statement)
    if not visit:
        actor = db.scalar(select(User).where(User.username == ACTOR, User.role == "intake_service", User.active.is_(False)))
        if not actor:
            raise HTTPException(503, "Check-in is unavailable. Please speak to reception.")
        try:
            patient = register_patient(db, data.name, data.date_of_birth)
            intake = IntakeInput.model_validate(data.model_dump(exclude={"name", "date_of_birth"}))
            visit = create_visit(db, request.app.state, patient, intake, actor.id, creation_key=key)
            link_patient_visit(db, key, visit)
            db.commit()
        except IntegrityError:
            db.rollback()
            visit = db.scalar(statement)
            if not visit:
                raise
    return {"visit": receipt(db, visit)}
