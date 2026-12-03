"""
Terminal output for DNSentinel's command-line tools (manage.py, sentinel.py,
app/scripts/), with Rich: one look for all of them.

    from app.cli import console, success, fail

Colors and boxes only reach a terminal: piped or under systemd, Rich prints
plain text.
"""
import sys

from rich.console import Console
from rich.panel import Panel
from rich.theme import Theme

THEME = Theme({
    'ok': 'bold green',
    'warn': 'bold yellow',
    'err': 'bold red',
    'muted': 'dim',
    'accent': 'bold cyan',
    'code': 'cyan',
})

console = Console(theme=THEME, highlight=False)
err_console = Console(theme=THEME, stderr=True, highlight=False)


def success(message):
    console.print(f'[ok]✓[/ok] {message}')


def info(message):
    console.print(f'[accent]•[/accent] {message}')


def warn(message):
    err_console.print(f'[warn]![/warn] {message}')


def error(message):
    err_console.print(f'[err]✗[/err] {message}')


def fail(message, code=1):
    """Print the error and exit."""
    error(message)
    sys.exit(code)


def panel(body, title, style='cyan'):
    console.print(Panel(body, title=f'[bold]{title}[/bold]', title_align='left', border_style=style, padding=(1, 2), expand=False))


def command(text):
    """A shell command to run, ready to copy."""
    return f'[code]{text}[/code]'
