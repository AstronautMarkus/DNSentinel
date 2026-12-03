"""
The settings page and the factory reset, on the installed app from test_install.

    cd dnsentinel && python -m unittest discover tests
"""
import os
import unittest

from sqlalchemy import inspect

from app.config import config
from test_install import InstallerCase


class SettingsTest(InstallerCase):
    def setUp(self):
        super().setUp()
        self.install()
        self.login()

    def app_context(self):
        from app import create_app
        return create_app().app_context()

    def add_account(self, email='user@example.com', password='user-pw-123', is_admin=None):
        from app.models.models import User
        with self.app_context():
            User.save_account('Someone', email, password, is_admin=is_admin)

    def test_installer_account_is_admin(self):
        page = self.client.get('/dashboard/settings/')
        self.assertEqual(page.status_code, 200)
        self.assertIn(b'/dashboard/settings/reset', page.data)

        self.add_account()
        self.client.get('/auth/logout')
        self.login('user@example.com', 'user-pw-123')
        page = self.client.get('/dashboard/settings/')
        self.assertEqual(page.status_code, 200)
        self.assertNotIn(b'/dashboard/settings/reset', page.data)
        reset = self.client.post('/dashboard/settings/reset', data={'reset_password': 'user-pw-123', 'reset_confirm': 'RESET'})
        self.assertEqual(reset.status_code, 403)
        self.assertTrue(config.is_installed())

    def test_account_and_password(self):
        renamed = self.client.post('/dashboard/settings/account', data={'name': 'Root', 'email': 'admin@example.com'})
        self.assertEqual(renamed.status_code, 302)

        # A new email address takes the password.
        data = {'name': 'Root', 'email': 'root@example.com'}
        self.assertEqual(self.client.post('/dashboard/settings/account', data=data).status_code, 400)
        data['current_password'] = 'admin-pw-123'
        self.assertEqual(self.client.post('/dashboard/settings/account', data=data).status_code, 302)

        change = {'password_current': 'nope', 'new_password': 'new-pw-1234', 'new_password_repeat': 'new-pw-1234'}
        self.assertEqual(self.client.post('/dashboard/settings/password', data=change).status_code, 400)
        change['password_current'] = 'admin-pw-123'
        self.assertEqual(self.client.post('/dashboard/settings/password', data={**change, 'new_password_repeat': 'x'}).status_code, 400)
        self.assertEqual(self.client.post('/dashboard/settings/password', data=change).status_code, 302)

        self.client.get('/auth/logout')
        self.assertEqual(self.login('root@example.com', 'new-pw-1234').headers['Location'], '/dashboard/home')

    def test_factory_reset(self):
        for wrong in ({'reset_password': 'nope', 'reset_confirm': 'RESET'},
                      {'reset_password': 'admin-pw-123', 'reset_confirm': 'reset'}):
            self.assertEqual(self.client.post('/dashboard/settings/reset', data=wrong).status_code, 400)
        self.assertTrue(config.is_installed())

        done = self.client.post('/dashboard/settings/reset', data={'reset_password': 'admin-pw-123', 'reset_confirm': 'RESET'})
        self.assertEqual(done.status_code, 200)
        token = done.data.decode().split('data-copy="')[1].split('"')[0]
        self.assertTrue(config.check_install_token(token))

        # Settings, key and tables are gone; the program and its config dir stay.
        self.assertFalse(config.is_installed())
        self.assertFalse(os.path.exists(config._path(config.KEY_FILE)))
        self.assertTrue(os.path.isdir(config.CONFIG_DIR))
        from sqlalchemy import create_engine
        self.assertEqual(inspect(create_engine(f'sqlite:///{self.db_file}')).get_table_names(), [])

        # Back to the installer, which takes the new token.
        self.assertEqual(self.client.get('/').headers['Location'], '/install')
        self.assertEqual(self.client.get('/dashboard/home').headers['Location'], '/install')
        self.form['email'] = 'new-admin@example.com'
        done = self.client.post('/install', data={**self.form, 'token': token})
        self.assertEqual(done.headers['Location'], '/auth/login')
        self.assertEqual(self.login().status_code, 200)  # the old account is gone
        self.assertEqual(self.login('new-admin@example.com').headers['Location'], '/dashboard/home')


class AdminUpgradeTest(InstallerCase):
    def test_first_account_becomes_admin(self):
        self.install()
        from app import create_app
        from app.models.models import User, db
        from app.models.schema import upgrade_schema
        with create_app().app_context():
            User.query.update({'is_admin': False})
            db.session.commit()
            self.assertEqual(upgrade_schema(db), ['made admin@example.com the admin'])
            self.assertEqual(upgrade_schema(db), [])


if __name__ == '__main__':
    unittest.main()
