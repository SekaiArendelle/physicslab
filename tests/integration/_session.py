"""Lazily share one anonymous session across live tests."""

from functools import cache

from physicslab import web


@cache
def get_user() -> web.User:
    """Log in on first use; propagate failures instead of skipping tests."""
    return web.anonymous_login()
