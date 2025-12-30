from __future__ import annotations

import json
from flask import request
from flask_login import current_user

from ..extensions import db
from ..models import AuditLog


def log_action(action: str, target=None, extra: dict | None = None) -> None:
    """
    Record user actions for 'useful features' and for report evidence.
    """
    try:
        uid = current_user.id if current_user.is_authenticated else None
    except Exception:
        uid = None

    target_type = None
    target_id = None
    if target is not None:
        target_type = target.__class__.__name__
        target_id = getattr(target, "id", None)

    meta = {
        "path": request.path if request else None,
        "method": request.method if request else None,
        "ip": request.headers.get("X-Forwarded-For", request.remote_addr) if request else None,
        "user_agent": request.headers.get("User-Agent") if request else None,
    }
    if extra:
        meta.update(extra)

    row = AuditLog(
        user_id=uid,
        action=action,
        target_type=target_type,
        target_id=target_id,
        meta_json=json.dumps(meta, ensure_ascii=False),
    )
    db.session.add(row)
    db.session.commit()
