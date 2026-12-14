"""TEMPORARY, for pull request 233 only: fails in whichever Windows shard
collects it, so CI shows what `pytest-windows` and `merge-gate` report when
one leg fails. Removed by the next commit; never merge it."""

import os


def test_this_fails_inside_a_shard() -> None:
    assert os.environ.get("PYTEST_SHARD_INDEX") is None, (
        "deliberate failure in shard " + os.environ.get("PYTEST_SHARD_INDEX", "?"))
