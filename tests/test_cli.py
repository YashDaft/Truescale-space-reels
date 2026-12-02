"""The database connection settings, checked without a database."""

from psycopg_pool import ConnectionPool

from agents import cli
from tests.pipeline_fakes import settings


class UnopenedPool:
    """Builds the real pool with our settings, so its own checks run, but never connects."""

    check_connection = ConnectionPool.check_connection
    made: list = []

    def __init__(self, url, **options):
        UnopenedPool.made.append(ConnectionPool(url, **{**options, "open": False}))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None


def test_the_pool_settings_are_valid_and_check_connections(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "ConnectionPool", UnopenedPool)
    test_settings = settings(tmp_path)
    test_settings.database_url = "postgresql://user@localhost/reels"

    with cli.connect(test_settings):
        pool = UnopenedPool.made[-1]

    assert pool.min_size <= pool.max_size
    assert pool._check is ConnectionPool.check_connection  # a dead connection is replaced, not used
