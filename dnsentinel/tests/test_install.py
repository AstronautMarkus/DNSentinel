"""
The web installer end to end, on SQLite in a temporary config dir.

    cd dnsentinel && python -m unittest discover tests
"""
import os
import tempfile
import unittest
from unittest import mock

from werkzeug.test import Client

from app.config import config


class InstallerCase(unittest.TestCase):
    """A fresh DNSentinel on SQLite, in a temporary config dir, and a client for it."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db_file = os.path.join(tmp.name, 'test.db')
        for patch in (
            mock.patch.object(config, 'CONFIG_DIR', os.path.join(tmp.name, 'config')),
            mock.patch.object(config, 'database_url', lambda database: f'sqlite:///{self.db_file}'),
        ):
            patch.start()
            self.addCleanup(patch.stop)

        import main
        self.client = Client(main.DNSentinel())
        self.form = {
            'db_host': 'localhost', 'db_port': '3306', 'db_name': 'dnsentinel', 'db_user': 'dnsentinel',
            'db_password': 'db-secret-pw', 'name': 'Admin', 'email': 'admin@example.com', 'password': 'admin-pw-123',
        }

    def install(self):
        done = self.client.post('/install', data={**self.form, 'token': config.new_install_token()})
        self.assertEqual(done.headers['Location'], '/auth/login')

    def login(self, email='admin@example.com', password='admin-pw-123'):
        return self.client.post('/auth/login', data={'email': email, 'password': password})


class InstallTest(InstallerCase):
    def test_install(self):
        # Every page leads to the installer, which wants a token first.
        self.assertEqual(self.client.get('/auth/login').headers['Location'], '/install')
        self.assertIn(b'manage.py install-token', self.client.get('/install').data)

        token = config.new_install_token()
        bad = self.client.post('/install', data={**self.form, 'token': 'guess'})
        self.assertEqual(bad.status_code, 200)
        self.assertFalse(config.is_installed())

        short = self.client.post('/install', data={**self.form, 'token': token, 'password': 'short'})
        self.assertEqual(short.status_code, 200)
        self.assertFalse(config.is_installed())

        done = self.client.post('/install', data={**self.form, 'token': token})
        self.assertEqual(done.headers['Location'], '/auth/login')
        self.assertTrue(config.is_installed())
        self.assertFalse(config.has_install_token())

        # Encrypted at rest, and read back as written.
        with open(config._path(config.CONFIG_FILE), 'rb') as f:
            self.assertNotIn(b'db-secret-pw', f.read())
        settings = config.load_settings()
        self.assertEqual(settings['database']['password'], 'db-secret-pw')
        self.assertFalse(settings['sentinel']['embedded'])

        # The app takes over: no installer, no sign-up, no public pages, and the account works.
        self.assertEqual(self.client.get('/install').status_code, 404)
        self.assertEqual(self.client.get('/').headers['Location'], '/auth/login')
        self.assertEqual(self.client.get('/auth/register').status_code, 404)
        wrong = self.client.post('/auth/login', data={'email': 'admin@example.com', 'password': 'nope'})
        self.assertEqual(wrong.status_code, 200)
        login = self.client.post('/auth/login', data={'email': 'admin@example.com', 'password': 'admin-pw-123'})
        self.assertEqual(login.headers['Location'], '/dashboard/home')
        self.assertEqual(self.client.get('/').headers['Location'], '/dashboard/home')

    def test_api_tokens_encrypted_at_rest(self):
        self.install()

        from sqlalchemy import text
        from app import create_app
        from app.models.models import Zone, db
        from app.models.schema import upgrade_schema

        def raw_tokens():
            return [row[0] for row in db.session.execute(text('SELECT api_token FROM zones ORDER BY id'))]

        with create_app().app_context():
            # A token saved through the model is stored encrypted and read back plain.
            db.session.add(Zone(name='new.example', zone_id='a' * 32, api_token='cf-token-new', user_id=1))
            # One stored in plaintext before encryption is read as it is...
            db.session.execute(text(
                "INSERT INTO zones (name, zone_id, api_token, user_id) VALUES ('old.example', :z, 'cf-token-old', 1)"
            ), {'z': 'b' * 32})
            db.session.commit()
            new_raw, old_raw = raw_tokens()
            self.assertTrue(new_raw.startswith(config.SECRET_PREFIX))
            self.assertNotIn('cf-token-new', new_raw)
            self.assertEqual(old_raw, 'cf-token-old')
            self.assertEqual(db.session.get(Zone, 2).api_token, 'cf-token-old')

            # ...until the schema upgrade (every deploy) encrypts it, once.
            self.assertEqual(upgrade_schema(db), ['encrypted 1 zones.api_token'])
            self.assertEqual(upgrade_schema(db), [])
            self.assertTrue(all(raw.startswith(config.SECRET_PREFIX) for raw in raw_tokens()))
            db.session.expire_all()
            self.assertEqual([z.api_token for z in Zone.query.order_by(Zone.id)], ['cf-token-new', 'cf-token-old'])

            # With another secret.key the token reads as missing instead of breaking the page.
            with open(config._path(config.KEY_FILE), 'wb') as f:
                f.write(config.Fernet.generate_key())
            db.session.expire_all()
            with self.assertLogs('app.models.models', 'WARNING'):
                self.assertIsNone(db.session.get(Zone, 1).api_token)


class DatabaseUrlTest(unittest.TestCase):
    def test_escapes_credentials(self):
        url = config.database_url({'host': 'db', 'port': '3306', 'name': 'dns', 'user': 'u', 'password': 'p@ss:/word'})
        self.assertEqual(url, 'mysql+pymysql://u:p%40ss%3A%2Fword@db:3306/dns')


if __name__ == '__main__':
    unittest.main()
