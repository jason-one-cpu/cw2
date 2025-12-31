from flask import Blueprint, abort, render_template
from flask_login import current_user, login_required

from ..models import AuditLog

bp = Blueprint("logs", __name__, url_prefix="/logs")


def _is_admin() -> bool:
    return (
        current_user.is_authenticated
        and (current_user.email or "").lower() == "admin@qq.com"
    )


@bp.get("/")
@login_required
def index():
    # ✅后端强制权限：不是 admin 直接 403
    if not _is_admin():
        abort(403)

    # ✅管理员可查看全站最近日志（最多200条）
    rows = (
        AuditLog.query
        .order_by(AuditLog.created_at.desc())
        .limit(200)
        .all()
    )

    return render_template("logs/index.html", rows=rows)
