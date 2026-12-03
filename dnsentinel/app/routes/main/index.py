from flask import redirect, url_for
from flask_login import current_user


def add_index_route(main_bp):
    @main_bp.route('/')
    def index():
        """No public pages: straight to the dashboard, or to sign in."""
        if current_user.is_authenticated:
            return redirect(url_for('dashboard.home'))
        return redirect(url_for('auth.login'))
