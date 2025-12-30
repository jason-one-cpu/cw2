from __future__ import annotations

from datetime import datetime
import json

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


def utcnow():
    return datetime.utcnow()


event_tags = db.Table(
    "event_tags",
    db.Column("event_id", db.Integer, db.ForeignKey("event.id"), primary_key=True),
    db.Column("tag_id", db.Integer, db.ForeignKey("tag.id"), primary_key=True),
)

registrations = db.Table(
    "registrations",
    db.Column("user_id", db.Integer, db.ForeignKey("user.id"), primary_key=True),
    db.Column("event_id", db.Integer, db.ForeignKey("event.id"), primary_key=True),
    db.Column("created_at", db.DateTime, nullable=False, default=utcnow),
)


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(40), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    created_events = db.relationship("Event", backref="owner", lazy="selectin")

    registered_events = db.relationship(
        "Event",
        secondary=registrations,
        back_populates="attendees",
        lazy="selectin",
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class Tag(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(40), unique=True, nullable=False)


class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=False)
    location = db.Column(db.String(120), nullable=True)

    start_time = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    owner_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    tags = db.relationship("Tag", secondary=event_tags, lazy="selectin")
    attendees = db.relationship(
        "User",
        secondary=registrations,
        back_populates="registered_events",
        lazy="selectin",
    )

    def is_past(self) -> bool:
        return bool(self.start_time and self.start_time < utcnow())

    def to_ics(self) -> str:
        """
        Minimal .ics (calendar export) – good demo feature.
        """
        if not self.start_time:
            raise ValueError("Event has no start_time for ICS export")

        dt = self.start_time.strftime("%Y%m%dT%H%M%SZ")
        uid = f"eventhub-{self.id}@eventhub"
        summary = self.title.replace("\n", " ").strip()
        desc = self.description.replace("\n", "\\n").strip()
        loc = (self.location or "Online").replace("\n", " ").strip()

        return (
            "BEGIN:VCALENDAR\r\n"
            "VERSION:2.0\r\n"
            "PRODID:-//EventHub//EN\r\n"
            "BEGIN:VEVENT\r\n"
            f"UID:{uid}\r\n"
            f"DTSTAMP:{utcnow().strftime('%Y%m%dT%H%M%SZ')}\r\n"
            f"DTSTART:{dt}\r\n"
            f"SUMMARY:{summary}\r\n"
            f"DESCRIPTION:{desc}\r\n"
            f"LOCATION:{loc}\r\n"
            "END:VEVENT\r\n"
            "END:VCALENDAR\r\n"
        )


class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    action = db.Column(db.String(80), nullable=False)
    target_type = db.Column(db.String(40), nullable=True)
    target_id = db.Column(db.Integer, nullable=True)

    meta_json = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", lazy="selectin")

    def meta(self) -> dict:
        if not self.meta_json:
            return {}
        try:
            return json.loads(self.meta_json)
        except Exception:
            return {}
