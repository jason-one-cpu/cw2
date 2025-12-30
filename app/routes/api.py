from __future__ import annotations

from flask import Blueprint, jsonify
from flask_login import login_required, current_user

from ..extensions import db
from ..models import Event, registrations, utcnow
from ..services.audit_log import log_action

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.post("/events/<int:event_id>/toggle_registration")
@login_required
def toggle_registration(event_id: int):
    ev = db.session.get(Event, event_id)
    if not ev:
        return jsonify({"ok": False, "message": "Event not found."}), 404

    if ev.owner_id == current_user.id:
        return jsonify({"ok": False, "message": "You cannot register for your own event."}), 403

    if ev.start_time and ev.start_time < utcnow():
        return jsonify({"ok": False, "message": "This event has already started/ended."}), 400

    # Check existing
    exists = db.session.execute(
        registrations.select().where(
            registrations.c.user_id == current_user.id,
            registrations.c.event_id == ev.id
        )
    ).first()

    if exists:
        db.session.execute(
            registrations.delete().where(
                registrations.c.user_id == current_user.id,
                registrations.c.event_id == ev.id
            )
        )
        db.session.commit()
        log_action("unregister_event", target=ev)
        msg = "Unregistered."
        registered = False
    else:
        db.session.execute(
            registrations.insert().values(user_id=current_user.id, event_id=ev.id)
        )
        db.session.commit()
        log_action("register_event", target=ev)
        msg = "Registered."
        registered = True

    # Count
    count = db.session.execute(
        registrations.select().where(registrations.c.event_id == ev.id)
    ).all()
    attendee_count = len(count)

    return jsonify({
        "ok": True,
        "registered": registered,
        "attendee_count": attendee_count,
        "message": msg,
    })
