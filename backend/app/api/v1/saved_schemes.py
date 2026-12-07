import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user
from app.core.responses import ok
from app.db.session import get_db
from app.models import SavedScheme, Scheme, User
from app.schemas.scheme import scheme_card
from app.services import assessment_service, scheme_service

router = APIRouter(prefix="/me/saved-schemes", tags=["saved"])


@router.get("")
def list_saved(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    latest = assessment_service.latest_by_scheme(db, user.id)
    rows = db.execute(select(Scheme, SavedScheme.created_at).join(SavedScheme, SavedScheme.scheme_id == Scheme.id)
                      .where(SavedScheme.user_id == user.id, Scheme.status == "ACTIVE")
                      .order_by(SavedScheme.created_at.desc())).all()
    items = [{**scheme_card(s, latest[s.id].explanation_json if s.id in latest else None, True),
              "saved_at": at.isoformat()} for s, at in rows]
    return ok({"items": items})


@router.post("/{scheme_id}", status_code=201)
def save(scheme_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    scheme_service.toggle_saved(db, user.id, scheme_id, True)
    return ok({"scheme_id": str(scheme_id), "saved": True})


@router.delete("/{scheme_id}", status_code=204)
def unsave(scheme_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    scheme_service.toggle_saved(db, user.id, scheme_id, False)
