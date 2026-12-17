"""Flask Blueprints and shared route decorators for CaptureMoments."""

from functools import wraps
from urllib.parse import urlparse

from flask import abort, redirect, request, url_for
from flask_login import current_user


def admin_required(view_func):
    """Restrict route access strictly to authenticated administrator accounts."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login", next=request.full_path))
        if not current_user.is_admin:
            abort(403)
        return view_func(*args, **kwargs)

    return wrapped


def is_safe_redirect_url(target: str | None) -> bool:
    """Ensure redirect targets stay within the local application host."""
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc and target.startswith("/")
