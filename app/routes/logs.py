from flask import Blueprint, render_template
from flask_login import login_required, current_user
from ..models import LogEntry

bp = Blueprint("logs", __name__, url_prefix="/logs")


@bp.get("/")
@login_required
def index():
    # 只显示当前用户的日志（更安全）
    logs = (
        LogEntry.query
        .filter(LogEntry.user_id == current_user.id)
        .order_by(LogEntry.timestamp.desc())
        .limit(200)
        .all()
    )
    return render_template("logs/index.html", logs=logs)
