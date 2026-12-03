"""
Danger zone: factory reset. Drops every table and forgets the settings and
their key, so DNSentinel is uninstalled (its files stay) and every process
goes back to the installer (see main.py and sentinel.py). The records in
Cloudflare are not touched.
"""
from flask import abort, current_app, flash, render_template, request
from flask_login import current_user, login_required, logout_user

from app.config.config import new_install_token, remove_settings
from app.i18n import t
from app.models.models import db
from . import settings_bp
from .account import RESET_WORD, render_settings


@settings_bp.route('/reset', methods=['POST'])
@login_required
def factory_reset():
    if not current_user.is_admin:
        abort(403)

    errors = {}
    if not current_user.check_password(request.form.get('reset_password', '')):
        errors['reset_password'] = 'settings.error.wrong_password'
    if request.form.get('reset_confirm', '').strip() != RESET_WORD:
        errors['reset_confirm'] = 'settings.reset.error.confirm'
    if errors:
        flash(t('settings.reset.flash.not_done'), 'danger')
        return render_settings(errors=errors, status=400)

    current_app.logger.warning('Factory reset by %s', current_user.email)
    logout_user()

    # This process's sentinel thread, before its tables go.
    runner = current_app.extensions.get('dnsentinel.sentinel')
    if runner:
        runner.stop(5)

    # Tables first: if that fails, DNSentinel is still installed and can be retried.
    db.session.remove()
    db.drop_all()
    db.engine.dispose()
    remove_settings()
    token = new_install_token()

    return render_template('settings/reset_done.html', token=token, install_url=request.script_root + '/install')
