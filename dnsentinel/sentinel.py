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
from app.config.config import is_installed
from app.models.models import db
from app.sentinel import SentinelRunner, configure_logging


def main():
    parser = argparse.ArgumentParser(description='Keep Cloudflare DNS records pointed at your public IP.')
    parser.add_argument('--once', action='store_true', help='run one check for every enabled user and exit')
    args = parser.parse_args()

    if args.once and not is_installed():
        print('DNSentinel is not installed yet: open the web installer first.')
        return 1

    configure_logging()
    if args.once:
        runner = SentinelRunner(create_app())
        results = runner.run_once(force=True)
        runner.release()
        if results is None:
            print('Another process holds the sentinel lease; nothing was checked.')
            return 1
        if not results:
            print('No enabled user has auto-update records.')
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
            print('DNSentinel is not installed yet; waiting for the web installer...', flush=True)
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
