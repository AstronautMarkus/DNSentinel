"""
The sentinel's check log: every pass is logged, also when nothing changed.
Cloudflare is faked; the database is the installed SQLite one from test_install.

    cd dnsentinel && python -m unittest discover tests
"""
from datetime import timedelta
from unittest import mock

from app.services.cloudflare import CloudflareError
from app.services.ip import DetectedIPs
from test_install import InstallerCase

ZONE_ID = 'a' * 32


class FakeCloudflare:
    """Serves `records` ({id: content}) and applies updates to it."""

    def __init__(self, records, fail=False):
        self.records, self.fail, self.updates = records, fail, []

    def __call__(self, api_token):
        return self

    def list_dns_records(self, zone_id, type=None):
        if self.fail:
            raise CloudflareError('down', status=None)
        return [{'id': rid, 'name': f'{rid}.example.com', 'type': 'A', 'content': ip, 'ttl': 1}
                for rid, ip in self.records.items()]

    def update_dns_record(self, zone_id, record_id, payload):
        self.updates.append((record_id, payload['content']))
        self.records[record_id] = payload['content']
        return {'id': record_id, 'name': f'{record_id}.example.com', 'type': 'A', 'content': payload['content'], 'ttl': 1}


class SentinelLogTest(InstallerCase):
    def setUp(self):
        super().setUp()
        self.install()
        from app import create_app
        from app.models.models import Record, SentinelSettings, Zone, db
        self.app = create_app()
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.addCleanup(self.ctx.pop)
        zone = Zone(name='example.com', zone_id=ZONE_ID, api_token='cf-token', user_id=1)
        for rid in ('www', 'home'):
            db.session.add(Record(zone=zone, record_id=rid, name=f'{rid}.example.com', type='A',
                                  ttl=1, content='203.0.113.10', auto_update=True))
        db.session.add(zone)
        db.session.commit()
        self.settings = SentinelSettings.for_user(1)
        self.detected = DetectedIPs('203.0.113.10', None, 'api.ipify.org', None, 0)

    def check(self, fake, trigger='schedule'):
        from app.sentinel import run_check
        with mock.patch('app.sentinel.engine.CloudflareClient', fake):
            return run_check(self.settings, self.detected, trigger=trigger)

    def runs(self):
        from app.models.models import SentinelRun
        return SentinelRun.query.order_by(SentinelRun.id).all()

    def test_logs_every_pass(self):
        # Nothing to change: still logged, with what it saw for each record.
        fake = FakeCloudflare({'www': '203.0.113.10', 'home': '203.0.113.10'})
        self.check(fake)
        (run,) = self.runs()
        self.assertEqual((run.status, run.trigger, run.checked, run.updated), ('ok', 'schedule', 2, 0))
        self.assertEqual((run.ipv4, run.ipv4_source), ('203.0.113.10', 'api.ipify.org'))
        self.assertEqual([e.action for e in run.entries], ['unchanged', 'unchanged'])
        self.assertEqual(fake.updates, [])

        # One record drifted: updated, and both outcomes logged.
        fake.records['home'] = '198.51.100.7'
        self.check(fake, trigger='manual')
        run = self.runs()[-1]
        self.assertEqual((run.trigger, run.updated), ('manual', 1))
        entries = {e.name: e for e in run.entries}
        self.assertEqual(entries['home.example.com'].action, 'updated')
        self.assertEqual(entries['home.example.com'].remote_ip, '198.51.100.7')
        self.assertEqual(entries['www.example.com'].action, 'unchanged')

        # Cloudflare unreachable: an error pass, each record failed with the reason.
        self.check(FakeCloudflare({}, fail=True))
        run = self.runs()[-1]
        self.assertEqual((run.status, run.failed), ('error', 2))
        self.assertEqual({e.action for e in run.entries}, {'failed'})
        self.assertEqual({e.detail for e in run.entries}, {'sentinel.reason.unreachable'})

    def test_retention(self):
        from app.models.models import SentinelRun, SentinelRunEntry, db, utcnow
        old = SentinelRun(user_id=1, started_at=utcnow() - timedelta(days=31), status='ok',
                          entries=[SentinelRunEntry(name='old.example.com', type='A', action='unchanged')])
        db.session.add(old)
        db.session.commit()
        self.check(FakeCloudflare({'www': '203.0.113.10', 'home': '203.0.113.10'}))
        self.assertEqual(len(self.runs()), 1)
        self.assertEqual(SentinelRunEntry.query.filter_by(name='old.example.com').count(), 0)

    def test_log_page(self):
        fake = FakeCloudflare({'www': '203.0.113.10', 'home': '198.51.100.7'})
        self.check(fake)
        self.check(fake)
        self.login()
        page = self.client.get('/dashboard/sentinel/log')
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.data.count(b'class="log-run'), 2)
        changes = self.client.get('/dashboard/sentinel/log?show=changes')
        self.assertEqual(changes.data.count(b'class="log-run'), 1)
        self.assertIn(b'198.51.100.7', changes.data)
        errors = self.client.get('/dashboard/sentinel/log?show=errors&page=9')
        self.assertEqual(errors.status_code, 200)
        self.assertEqual(errors.data.count(b'class="log-run'), 0)
