import sys
import os

# root directory to sys.path to allow relative imports
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, '..', '..'))
sys.path.insert(0, project_root)

from rich.prompt import Confirm
from rich.table import Table

from app.cli import command, console, fail, info, success, warn
from app.config.config import is_installed
from app.models.models import db
from app.models.schema import upgrade_schema
from app import create_app


def _app():
    if not is_installed():
        fail('DNSentinel is not installed yet: open the web installer first.')
    return create_app()


def init_db():
    """Creates missing tables and adds missing columns, keeping existing data."""
    app = _app()
    with app.app_context(), console.status('Upgrading the database...'):
        changes = upgrade_schema(db)
    if not changes:
        success('The database is up to date.')
        return
    table = Table(show_header=False, box=None, padding=(0, 1))
    for change in changes:
        table.add_row('[ok]+[/ok]', change)
    console.print(table)
    success(f'Database upgraded ({len(changes)} change{"s" if len(changes) != 1 else ""}).')


def reset_db(auto_confirm=False):
    """Drops all tables and recreates them."""
    app = _app()
    with app.app_context():
        warn('This deletes every table and all their data: accounts, zones, records.')
        if not auto_confirm and not Confirm.ask('Are you sure?', default=False):
            info('Cancelled. Nothing was changed.')
            return
        with console.status('Dropping and recreating the tables...'):
            db.drop_all()
            db.create_all()
        success('Database reinitialized.')
        console.print(f'  Add a sign-in account with: {command("python manage.py user EMAIL --admin")}')
        console.print('  [muted]To erase the settings too, use Settings → Danger zone in the dashboard.[/muted]')


def print_help():
    table = Table(title='Usage: python app/scripts/init_db.py [FLAG]', title_justify='left', show_header=False, box=None)
    table.add_column(style='accent')
    table.add_column()
    table.add_row('(none)', 'Create missing tables and columns, keeping existing data. Run it after updating.')
    table.add_row('--reset', 'Drop all tables and recreate them (asks first)')
    table.add_row('--fresh', 'Same as --reset, without asking')
    table.add_row('--help', 'Show this help')
    console.print(table)


if __name__ == "__main__":
    flags = {'--reset': reset_db, '--fresh': lambda: reset_db(auto_confirm=True), '--help': print_help}
    if len(sys.argv) > 1:
        flag = sys.argv[1]
        if flag not in flags:
            print_help()
            fail(f'Invalid flag: {flag}. No action was performed.')
        flags[flag]()
    else:
        init_db()
