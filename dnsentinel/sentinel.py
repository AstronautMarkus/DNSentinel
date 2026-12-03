"""
Run the DNSentinel IP sentinel on its own, without the web dashboard.

    python sentinel.py           # loop forever (the dnsentinel-sentinel service)
    python sentinel.py --once    # check every enabled user now, then exit (cron)

After a factory reset it waits for the web installer again.

The web app (main.py) can also run it in a background thread when the
config's sentinel.embedded is true; a database lease keeps the two from
doubling up.
"""
import argparse
import signal
import sys
import time

from app import create_app
from app.cli import console, error, info, warn
from app.config.config import is_installed
from app.models.models import db
from app.sentinel import SentinelRunner, configure_logging


def print_results(results):
    """The --once run as a table, one row per user."""
    from rich.markup import escape
    from rich.table import Table
    from app.i18n import t

    table = Table(title='Sentinel check', title_justify='left', header_style='bold')
    table.add_column('User', justify='right', style='muted')
    table.add_column('Status')
    table.add_column('Records')
    table.add_column('Target IPs', no_wrap=True)
    table.add_column('Message', style='muted', ratio=1)
    for user_id, result in results:
        records = f'{result.checked} checked · [ok]{result.updated} updated[/]'
        if result.failed:
            records += f' · [err]{result.failed} failed[/]'
        if result.skipped:
            records += f' · [muted]{result.skipped} skipped[/]'
        ips = '\n'.join(ip for ip in (result.ipv4, result.ipv6) if ip) or '-'
        status = '[err]error[/]' if result.status == 'error' else '[ok]ok[/]'
        message = escape(t(result.message, default=result.message)) if result.message else ''
        table.add_row(str(user_id), status, records, ips, message)
    console.print(table)


def main():
    parser = argparse.ArgumentParser(description='Keep Cloudflare DNS records pointed at your public IP.')
    parser.add_argument('--once', action='store_true', help='run one check for every enabled user and exit')
    args = parser.parse_args()

    if args.once and not is_installed():
        error('DNSentinel is not installed yet: open the web installer first.')
        return 1

    configure_logging()
    if args.once:
        runner = SentinelRunner(create_app())
        results = runner.run_once(force=True, trigger='cli')
        runner.release()
        if results is None:
            warn('Another process holds the sentinel lease; nothing was checked.')
            return 1
        if not results:
            info('No enabled user has auto-update records.')
            return 0
        print_results(results)
        return 1 if any(result.status == 'error' for _, result in results) else 0

    stopping = False
    runner = None

    def stop(*_):
        nonlocal stopping
        stopping = True
        if runner:
            runner.stop()  # between ticks, so the lease is handed back before exiting

    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, stop)

    # run_forever() also returns after a factory reset: wait for the next installation.
    while not stopping:
        if not is_installed():
            # The service starts with the web one, before anyone has gone through the installer.
            info('DNSentinel is not installed yet; waiting for the web installer...')
            while not is_installed() and not stopping:
                time.sleep(10)
            if stopping:
                break
        app = create_app()
        runner = SentinelRunner(app)
        runner.run_forever()
        with app.app_context():
            db.engine.dispose()
    return 0


if __name__ == '__main__':
    sys.exit(main())
