from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from io import BytesIO

from sqlalchemy import func

from ..extensions import db
from ..forms import EventForm
from ..models import AuditLog, Event, Tag, registrations
from ..services.audit_log import log_action
from ..services.recommender import recommend_for_user

events_bp = Blueprint("events", __name__)


def _paginate_tuple_query(query, page: int, per_page: int):
    """
    可靠分页：专门用于 query 返回多列（例如 (Event, reg_count)）的情况。
    不用 db.paginate / query.paginate，避免某些版本在多列时“标量化”导致只返回 Event。
    """
    if page is None or page < 1:
        page = 1
    if per_page is None or per_page < 1:
        per_page = 8

    total = query.order_by(None).count()
    items = query.limit(per_page).offset((page - 1) * per_page).all()

    pages = (total + per_page - 1) // per_page if total else 1

    class P:
        pass

    p = P()
    p.page = page
    p.per_page = per_page
    p.total = total
    p.items = items
    p.pages = pages
    p.has_prev = page > 1
    p.has_next = page < pages
    p.prev_num = page - 1
    p.next_num = page + 1
    return p


def _is_admin() -> bool:
    """
    Only the account with email admin@qq.com is treated as admin.
    """
    if not current_user.is_authenticated:
        return False
    return (current_user.email or "").strip().lower() == "admin@qq.com"


@events_bp.get("/events")
def list_events():
    q = (request.args.get("q") or "").strip()
    tag_id = request.args.get("tag", type=int)
    sort = request.args.get("sort") or "newest"
    page = request.args.get("page", type=int, default=1)
    per_page = 8

    # Registration counts subquery
    cnt_sub = (
        db.session.query(
            registrations.c.event_id.label("event_id"),
            func.count(registrations.c.user_id).label("reg_count"),
        )
        .group_by(registrations.c.event_id)
        .subquery()
    )

    reg_count = func.coalesce(cnt_sub.c.reg_count, 0).label("reg_count")

    query = (
        db.session.query(Event, reg_count)
        .outerjoin(cnt_sub, Event.id == cnt_sub.c.event_id)
    )

    if q:
        like = f"%{q}%"
        query = query.filter((Event.title.ilike(like)) | (Event.description.ilike(like)))

    if tag_id:
        query = query.filter(Event.tags.any(Tag.id == tag_id))

    if sort == "popular":
        query = query.order_by(reg_count.desc(), Event.created_at.desc())
    elif sort == "upcoming":
        query = query.order_by(Event.start_time.asc().nullslast(), Event.created_at.desc())
    else:
        query = query.order_by(Event.created_at.desc())

    # IMPORTANT: 使用稳定的 tuple 分页
    pagination = _paginate_tuple_query(query, page, per_page)
    rows = pagination.items  # list[(Event, reg_count)]

    tags = Tag.query.order_by(Tag.name.asc()).all()
    return render_template(
        "events/list.html",
        rows=rows,
        tags=tags,
        q=q,
        tag_id=tag_id,
        sort=sort,
        pagination=pagination,
    )


@events_bp.route("/events/new", methods=["GET", "POST"])
@login_required
def new_event():
    form = EventForm()
    form.tags.choices = [(t.id, t.name) for t in Tag.query.order_by(Tag.name.asc()).all()]

    if form.validate_on_submit():
        ev = Event(
            title=form.title.data.strip(),
            description=form.description.data.strip(),
            location=(form.location.data or "").strip() or None,
            start_time=form.start_time.data,
            owner_id=current_user.id,
        )
        ev.tags = Tag.query.filter(Tag.id.in_(form.tags.data)).all()

        db.session.add(ev)
        db.session.commit()
        log_action("create_event", target=ev)

        flash("Event created.", "success")
        return redirect(url_for("events.detail", event_id=ev.id))

    return render_template("events/form.html", form=form, mode="create")


@events_bp.get("/events/<int:event_id>")
def detail(event_id: int):
    ev = db.session.get(Event, event_id)
    if not ev:
        return render_template("errors/404.html"), 404

    attendee_count = (
        db.session.query(func.count(registrations.c.user_id))
        .filter(registrations.c.event_id == ev.id)
        .scalar()
        or 0
    )

    is_owner = current_user.is_authenticated and ev.owner_id == current_user.id

    is_registered = False
    if current_user.is_authenticated:
        exists = db.session.execute(
            registrations.select().where(
                registrations.c.user_id == current_user.id,
                registrations.c.event_id == ev.id,
            )
        ).first()
        is_registered = bool(exists)

    can_register = (
        current_user.is_authenticated
        and (not is_owner)
        and (not ev.is_past())
    )

    return render_template(
        "events/detail.html",
        ev=ev,
        attendee_count=attendee_count,
        is_owner=is_owner,
        is_registered=is_registered,
        can_register=can_register,
    )


@events_bp.route("/events/<int:event_id>/edit", methods=["GET", "POST"])
@login_required
def edit_event(event_id: int):
    ev = db.session.get(Event, event_id)
    if not ev:
        return render_template("errors/404.html"), 404
    if ev.owner_id != current_user.id:
        return render_template("errors/403.html"), 403

    form = EventForm(obj=ev)
    form.tags.choices = [(t.id, t.name) for t in Tag.query.order_by(Tag.name.asc()).all()]
    if request.method == "GET":
        form.tags.data = [t.id for t in ev.tags]

    if form.validate_on_submit():
        ev.title = form.title.data.strip()
        ev.description = form.description.data.strip()
        ev.location = (form.location.data or "").strip() or None
        ev.start_time = form.start_time.data
        ev.tags = Tag.query.filter(Tag.id.in_(form.tags.data)).all()

        db.session.commit()
        log_action("edit_event", target=ev)
        flash("Event updated.", "success")
        return redirect(url_for("events.detail", event_id=ev.id))

    return render_template("events/form.html", form=form, mode="edit", ev=ev)


@events_bp.post("/events/<int:event_id>/delete")
@login_required
def delete_event(event_id: int):
    ev = db.session.get(Event, event_id)
    if not ev:
        return render_template("errors/404.html"), 404
    if ev.owner_id != current_user.id:
        return render_template("errors/403.html"), 403

    db.session.delete(ev)
    db.session.commit()
    log_action("delete_event", extra={"event_id": event_id})

    flash("Event deleted.", "info")
    return redirect(url_for("events.list_events"))


@events_bp.get("/events/<int:event_id>/ics")
def export_ics(event_id: int):
    ev = db.session.get(Event, event_id)
    if not ev:
        return render_template("errors/404.html"), 404
    if not ev.start_time:
        flash("This event has no start time to export.", "warning")
        return redirect(url_for("events.detail", event_id=ev.id))

    ics = ev.to_ics().encode("utf-8")
    f = BytesIO(ics)
    return send_file(
        f,
        mimetype="text/calendar",
        as_attachment=True,
        download_name=f"event_{ev.id}.ics",
    )


@events_bp.get("/events/recommended")
@login_required
def recommended():
    cnt_sub = (
        db.session.query(
            registrations.c.event_id.label("event_id"),
            func.count(registrations.c.user_id).label("reg_count"),
        )
        .group_by(registrations.c.event_id)
        .subquery()
    )
    reg_count = func.coalesce(cnt_sub.c.reg_count, 0).label("reg_count")

    rows = (
        db.session.query(Event, reg_count)
        .outerjoin(cnt_sub, Event.id == cnt_sub.c.event_id)
        .order_by(Event.created_at.desc())
        .all()
    )

    recs = recommend_for_user(current_user, rows, top_k=12)
    return render_template("events/recommended.html", recs=recs)


@events_bp.get("/me")
@login_required
def my_hub():
    created = Event.query.filter_by(owner_id=current_user.id).order_by(Event.created_at.desc()).all()
    registered = list(current_user.registered_events)
    return render_template("events/my.html", created=created, registered=registered)


@events_bp.get("/logs")
@login_required
def logs():
    """
    Admin-only logs.
    """
    if not _is_admin():
        return render_template("errors/403.html"), 403

    rows = (
        AuditLog.query
        .order_by(AuditLog.created_at.desc())
        .limit(200)
        .all()
    )
    return render_template("logs/index.html", rows=rows)
