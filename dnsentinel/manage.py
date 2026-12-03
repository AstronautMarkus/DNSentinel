"""
DNSentinel administration. Run it as the user that owns config/ (on a
server installed with deploy/install.sh: sudo -u dnsentinel .venv/bin/python manage.py ...).

    python manage.py install-token     # token for the web installer
    python manage.py config show       # print the decrypted settings
    python manage.py config edit       # edit them in $EDITOR; saved encrypted again
    python manage.py user EMAIL        # add a sign-in account, or reset its password
    python manage.py user EMAIL --admin   # ...and make it an admin
    python manage.py users             # list the accounts

Restart DNSentinel after editing the settings:
    sudo systemctl restart dnsentinel-web dnsentinel-sentinel
"""
import argparse
import json
import os
import pwd
import shlex
import subprocess
import sys
import tempfile

from rich.json import JSON
from rich.markup import escape
from rich.prompt import Confirm, Prompt
from rich.table import Table

from app.cli import command, console, fail, panel, success, warn
from app.config.config import CONFIG_DIR, flask_config, is_installed, load_settings, new_install_token, save_settings

RESTART = 'sudo systemctl restart dnsentinel-web dnsentinel-sentinel'


def install_token(_):
    if is_installed():
        fail('DNSentinel is already installed. To start over, use [bold]Settings → Danger zone[/bold] in the dashboard.')
    token = new_install_token()
    panel(
        f'[bold]{token}[/bold]\n\n'
        '[muted]Open DNSentinel in your browser and paste it in the installer.\n'
        'It works once; run this again for a new one.[/muted]',
        'Install token',
    )


def config_show(_):
    console.print(JSON(json.dumps(load_settings())))
    if console.is_terminal:
        warn('These are the decrypted settings, database password included.')


def config_edit(_):
    editor = shlex.split(os.environ.get('EDITOR', 'vi'))
    fd, path = tempfile.mkstemp(suffix='.json')  # 0600, removed below
    try:
        with os.fdopen(fd, 'w') as f:
            json.dump(load_settings(), f, indent=2)
        while True:
            subprocess.run([*editor, path], check=True)
            try:
                with open(path) as f:
                    settings = json.load(f)
                flask_config(settings)  # has what DNSentinel needs
                break
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                warn(f'Invalid settings: {escape(repr(exc))}')
                if not Confirm.ask('Edit again?', default=True):
                    fail('Nothing was saved.')
        save_settings(settings)
        success('Settings saved, encrypted.')
        console.print(f'  Restart DNSentinel to apply them: {command(RESTART)}')
    finally:
        os.remove(path)


def user(args):
    from app import create_app
    from app.models.models import User

    with create_app().app_context():
        existing = User.query.filter_by(email=args.email).first()
        action = 'Updating' if existing else 'Creating'
        console.print(f'{action} [accent]{escape(args.email)}[/accent]{" as an admin" if args.admin else ""}')

        name = (Prompt.ask('Name', default=existing.name) if existing else Prompt.ask('Name')).strip()
        if not name:
            fail('A name is required.')
        password = Prompt.ask(f'Password [muted](at least {User.MIN_PASSWORD_LENGTH} characters)[/muted]', password=True)
        if len(password) < User.MIN_PASSWORD_LENGTH:
            fail(f'The password needs at least {User.MIN_PASSWORD_LENGTH} characters.')
        if Prompt.ask('Repeat it', password=True) != password:
            fail('The passwords do not match.')
        User.save_account(name, args.email, password, is_admin=True if args.admin else None)
        success(f'{"Updated" if existing else "Created"} {escape(args.email)}.')


def users(_):
    from app import create_app
    from app.models.models import User, Zone, db

    with create_app().app_context():
        rows = (db.session.query(User, db.func.count(Zone.id))
                .outerjoin(Zone, Zone.user_id == User.id).group_by(User.id).order_by(User.id).all())
    table = Table(title='Accounts', title_justify='left', header_style='bold')
    table.add_column('ID', justify='right', style='muted')
    table.add_column('Name')
    table.add_column('Email', style='accent')
    table.add_column('Role')
    table.add_column('Zones', justify='right')
    for account, zones in rows:
        role = '[warn]admin[/warn]' if account.is_admin else 'user'
        table.add_row(str(account.id), escape(account.name), escape(account.email), role, str(zones))
    console.print(table)


def main():
    parser = argparse.ArgumentParser(description='DNSentinel administration.')
    commands = parser.add_subparsers(required=True)
    commands.add_parser('install-token', help='create a token for the web installer').set_defaults(run=install_token)
    config = commands.add_parser('config', help='show or edit the encrypted settings').add_subparsers(required=True)
    config.add_parser('show').set_defaults(run=config_show)
    config.add_parser('edit').set_defaults(run=config_edit)
    user_parser = commands.add_parser('user', help='add a sign-in account, or reset its password')
    user_parser.add_argument('email')
    user_parser.add_argument('--admin', action='store_true', help='make it an admin (system settings, factory reset)')
    user_parser.set_defaults(run=user)
    commands.add_parser('users', help='list the accounts').set_defaults(run=users)
    args = parser.parse_args()

    # Files written as anyone else (root) would be unreadable by the services.
    if os.path.isdir(CONFIG_DIR) and os.stat(CONFIG_DIR).st_uid != os.getuid():
        owner = pwd.getpwuid(os.stat(CONFIG_DIR).st_uid).pw_name
        fail(f'Run this as [bold]{owner}[/bold], who owns {CONFIG_DIR}:\n'
             f'  {command(escape(f"sudo -u {owner} {sys.executable} {shlex.join(sys.argv)}"))}')

    try:
        args.run(args)
    except RuntimeError as exc:  # not installed, or settings that cannot be decrypted
        fail(escape(str(exc)))
    except KeyboardInterrupt:
        console.print()
        fail('Cancelled.', 130)


if __name__ == '__main__':
    main()
