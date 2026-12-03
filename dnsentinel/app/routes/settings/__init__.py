from flask import Blueprint

settings_bp = Blueprint('settings', __name__)

from . import account, reset  # noqa: E402,F401
