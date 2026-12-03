"""Settings page: the signed-in account, and (admins) the system settings."""
from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.config.config import CONFIG_DIR, load_settings
from app.i18n import t
from app.models.models import User, db
from . import settings_bp


def render_settings(profile=None, errors=None, status=200):
    profile = profile or {'name': current_user.name, 'email': current_user.email}
    system = None
    if current_user.is_admin:
        settings = load_settings()
        system = {
            'database': settings['database'],
            'config_dir': CONFIG_DIR,
            'secure_cookies': settings.get('secure_cookies', False),
            'sentinel': settings.get('sentinel', {}),
            'accounts': User.query.count(),
        }
    return render_template(
        'settings/index.html', profile=profile, errors=errors or {}, system=system,
        min_password=User.MIN_PASSWORD_LENGTH, reset_word=RESET_WORD,
    ), status


# Typed to confirm a factory reset (see reset.py).
RESET_WORD = 'RESET'


@settings_bp.route('/')
@login_required
def index():
    return render_settings()


@settings_bp.route('/account', methods=['POST'])
@login_required
def save_account():
    profile = {
        'name': (request.form.get('name') or '').strip(),
        'email': (request.form.get('email') or '').strip(),
    }
    errors = {}
    if not profile['name']:
        errors['name'] = 'settings.error.name_required'
    if not profile['email'] or '@' not in profile['email']:
        errors['email'] = 'settings.error.email_invalid'
    elif profile['email'] != current_user.email:
        if User.query.filter(User.email == profile['email'], User.id != current_user.id).first():
            errors['email'] = 'settings.error.email_taken'
        # The address signs in: changing it takes the password, like changing the password does.
        elif not current_user.check_password(request.form.get('current_password', '')):
            errors['current_password'] = 'settings.error.wrong_password'

    if errors:
        flash(t('settings.flash.invalid'), 'danger')
        return render_settings(profile, errors, status=400)

    current_user.name = profile['name']
    current_user.email = profile['email']
    db.session.commit()
    flash(t('settings.flash.account_saved'), 'success')
    return redirect(url_for('settings.index'))


@settings_bp.route('/password', methods=['POST'])
@login_required
def change_password():
    new = request.form.get('new_password', '')
    errors = {}
    if not current_user.check_password(request.form.get('password_current', '')):
        errors['password_current'] = 'settings.error.wrong_password'
    elif len(new) < User.MIN_PASSWORD_LENGTH:
        errors['new_password'] = 'settings.error.password_short'
    elif new != request.form.get('new_password_repeat', ''):
        errors['new_password_repeat'] = 'settings.error.password_mismatch'

    if errors:
        flash(t('settings.flash.invalid'), 'danger')
        return render_settings(errors=errors, status=400)

    current_user.set_password(new)
    db.session.commit()
    flash(t('settings.flash.password_saved'), 'success')
    return redirect(url_for('settings.index'))
