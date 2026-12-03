"""
The sentinel pass for one user: work out the IPs their records should point
at, compare them with what Cloudflare actually serves, and patch whatever
drifted. Used by the background runner (runner.py) and by "Check now".

Comparing against Cloudflare (not the local copy) means a record edited by
hand in the Cloudflare dashboard is put back on the next pass as well.

Every pass is logged (SentinelRun, one SentinelRunEntry per record), also
when nothing changed; Update keeps only the changes and failures.
"""
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import timedelta

from app.models.models import db, utcnow, Record, SentinelRun, SentinelRunEntry, Update, Zone
from app.services.cloudflare import CloudflareClient, CloudflareError
from app.services.ip import detect_public_ips, same_ip


@dataclass
class CheckResult:
    ipv4: str | None = None
    ipv6: str | None = None
    checked: int = 0
    updated: int = 0
    failed: int = 0
    # Records whose IP family has no address (e.g. AAAA without IPv6).
    skipped: int = 0
    # Why the whole pass could not run, or the last record failure.
    message: str | None = None
    fatal: bool = False
    ipv4_source: str | None = None
    ipv6_source: str | None = None
    # One SentinelRunEntry per record, for the log.
    entries: list = field(default_factory=list)

    def log(self, record, action, remote_ip=None, target_ip=None, detail=None):
        self.entries.append(SentinelRunEntry(
            record_pk=record.id, zone_name=record.zone.name if record.zone else None,
            name=record.name, type=record.type, remote_ip=remote_ip, target_ip=target_ip,
            action=action, detail=detail,
        ))

    @property
    def status(self):
        return 'error' if self.fatal or self.failed else 'ok'

    def summary(self):
        return {'checked': self.checked, 'updated': self.updated, 'failed': self.failed, 'skipped': self.skipped}


def target_ips(settings, detected=None):
    """(ipv4, ipv6) the user's records should point at; None for a family without one."""
    if settings.ip_mode == 'manual':
        return settings.manual_ipv4 or None, settings.manual_ipv6 or None
    detected = detected or detect_public_ips()
    return detected.ipv4, detected.ipv6


def watched_records(user_id):
    return (Record.query.join(Zone)
            .filter(Zone.user_id == user_id, Record.auto_update.is_(True))
            .order_by(Zone.name, Record.name, Record.type)
            .all())


def run_check(settings, detected=None, trigger='schedule'):
    """
    Run one pass for `settings.user_id`, record the outcome on `settings`,
    log it (SentinelRun) and commit. `trigger`: see SentinelRun.TRIGGERS.
    """
    started, clock = utcnow(), time.monotonic()
    result = CheckResult()
    if settings.ip_mode == 'manual':
        result.ipv4, result.ipv6 = target_ips(settings)
        result.ipv4_source = 'manual' if result.ipv4 else None
        result.ipv6_source = 'manual' if result.ipv6 else None
    else:
        detected = detected or detect_public_ips()
        result.ipv4, result.ipv6 = detected.ipv4, detected.ipv6
        result.ipv4_source, result.ipv6_source = detected.ipv4_source, detected.ipv6_source

    if not (result.ipv4 or result.ipv6):
        # Never touch records when we don't know where they should point.
        result.fatal = True
        result.message = 'sentinel.reason.no_ip' if settings.ip_mode == 'auto' else 'sentinel.reason.no_manual_ip'
    else:
        by_zone = defaultdict(list)
        for record in watched_records(settings.user_id):
            by_zone[record.zone].append(record)
        for zone, records in by_zone.items():
            _check_zone(zone, records, result)

    now = utcnow()
    settings.last_run_at = now
    settings.next_run_at = now + timedelta(minutes=settings.interval_minutes)
    settings.current_ipv4, settings.current_ipv6 = result.ipv4, result.ipv6
    settings.last_status = result.status
    settings.last_message = result.message
    settings.last_summary = result.summary()

    db.session.add(SentinelRun(
        user_id=settings.user_id, started_at=started, trigger=trigger,
        duration_ms=int((time.monotonic() - clock) * 1000),
        ip_mode=settings.ip_mode, ipv4=result.ipv4, ipv6=result.ipv6,
        ipv4_source=result.ipv4_source, ipv6_source=result.ipv6_source,
        status=result.status, message=result.message, entries=result.entries, **result.summary(),
    ))
    prune_log(settings)
    db.session.commit()
    return result


def prune_log(settings):
    """Drop the user's logged passes older than their retention."""
    cutoff = utcnow() - timedelta(days=settings.log_retention_days or 30)
    expired = (SentinelRun.user_id == settings.user_id, SentinelRun.started_at < cutoff)
    # Bulk deletes skip the ORM cascade (and SQLite skips ON DELETE): entries first.
    old_ids = db.session.query(SentinelRun.id).filter(*expired).scalar_subquery()
    SentinelRunEntry.query.filter(SentinelRunEntry.run_id.in_(old_ids)).delete(synchronize_session=False)
    SentinelRun.query.filter(*expired).delete(synchronize_session=False)


def _check_zone(zone, records, result):
    client = CloudflareClient(zone.api_token)
    try:
        # One list call per record type instead of one GET per record.
        remote = {}
        for rtype in sorted({record.type for record in records}):
            remote.update({r['id']: r for r in client.list_dns_records(zone.zone_id, type=rtype)})
    except CloudflareError as err:
        for record in records:
            result.checked += 1
            target = result.ipv4 if record.type == 'A' else result.ipv6
            result.log(record, 'failed', None, target, _reason(err))
            _log_failure(record, record.content, None, _reason(err), result)
        return

    for record in records:
        result.checked += 1
        target = result.ipv4 if record.type == 'A' else result.ipv6
        if not target:
            result.skipped += 1
            result.log(record, 'skipped', record.content, None, 'sentinel.reason.no_family_ip')
            continue

        current = remote.get(record.record_id)
        if current is None:
            record.active = False
            result.log(record, 'missing', None, target, 'sentinel.reason.record_missing')
            _log_failure(record, record.content, target, 'sentinel.reason.record_missing', result)
            continue

        remote_ip = current.get('content')
        if same_ip(remote_ip, target):
            record.update_from_cloudflare(current)
            result.log(record, 'unchanged', remote_ip, target)
            continue

        try:
            updated = client.update_dns_record(zone.zone_id, record.record_id, {'content': target})
        except CloudflareError as err:
            record.update_from_cloudflare(current)
            result.log(record, 'failed', remote_ip, target, _reason(err))
            _log_failure(record, remote_ip, target, _reason(err), result)
            continue

        record.update_from_cloudflare(updated)
        db.session.add(Update(record=record, old_ip=remote_ip, new_ip=target, status='updated'))
        result.log(record, 'updated', remote_ip, target)
        result.updated += 1


def _reason(err):
    if err.status is None:
        return 'sentinel.reason.unreachable'
    if err.is_auth_error:
        return 'sentinel.reason.forbidden'
    return str(err)


def _log_failure(record, old_ip, new_ip, reason, result):
    result.failed += 1
    result.message = reason
    # A broken token fails every few minutes; log it once, not on every pass.
    last = (Update.query.filter_by(record_id_fk=record.id)
            .order_by(Update.timestamp.desc(), Update.id.desc()).first()) if record.id else None
    if last and last.status == 'failed' and last.response == reason:
        return
    db.session.add(Update(record=record, old_ip=old_ip, new_ip=new_ip, status='failed', response=reason))
