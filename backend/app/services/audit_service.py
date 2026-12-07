from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog


def audit(db: Session, actor_id, action: str, target_type: str, target_id: Any = None,
          metadata: dict | None = None) -> None:
    """Add an audit row in the caller's transaction (committed together with the change)."""
    db.add(AuditLog(actor_id=actor_id, action=action, target_type=target_type,
                    target_id=str(target_id) if target_id is not None else None, metadata_json=metadata or {}))
