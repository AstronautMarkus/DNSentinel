"""The check log: every sentinel pass for the signed-in user, with what it did to each record."""
from datetime import timedelta

from flask import render_template, request
from flask_login import current_user, login_required
from sqlalchemy import func, or_
from sqlalchemy.orm import selectinload

from app.models.models import SentinelRun, SentinelSettings, db, utcnow
from . import sentinel_bp

PER_PAGE = 50
FILTERS = ('all', 'changes', 'errors')


@sentinel_bp.route('/log', methods=['GET'])
@login_required
def check_log():
    show = request.args.get('show')
    show = show if show in FILTERS else 'all'
    page = max(request.args.get('page', 1, type=int), 1)

    runs = SentinelRun.query.filter(SentinelRun.user_id == current_user.id)
    if show == 'changes':
        runs = runs.filter(or_(SentinelRun.updated > 0, SentinelRun.failed > 0))
    elif show == 'errors':
        runs = runs.filter(SentinelRun.status == 'error')

    total = runs.count()
    pages = max((total + PER_PAGE - 1) // PER_PAGE, 1)
    page = min(page, pages)
    items = (runs.options(selectinload(SentinelRun.entries))
             .order_by(SentinelRun.started_at.desc(), SentinelRun.id.desc())
             .offset((page - 1) * PER_PAGE).limit(PER_PAGE).all())

    # The last 24 hours, whatever the filter.
    day = db.session.query(
        func.count(SentinelRun.id),
        func.coalesce(func.sum(SentinelRun.updated), 0),
        func.coalesce(func.sum(SentinelRun.failed), 0),
        func.avg(SentinelRun.duration_ms),
    ).filter(SentinelRun.user_id == current_user.id, SentinelRun.started_at >= utcnow() - timedelta(days=1)).one()

    return render_template(
        'sentinel/log.html', runs=items, show=show, page=page, pages=pages, total=total,
        day={'checks': day[0], 'updated': int(day[1]), 'failed': int(day[2]),
             'avg_ms': int(day[3]) if day[3] is not None else None},
        settings=SentinelSettings.for_user(current_user.id),
    )
