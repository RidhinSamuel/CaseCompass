"""Live tests spend real provider calls, so they also need an explicit `-m live`.

GEMINI_API_KEY alone is not enough: a developer or CI shell that has the key exported would
otherwise run them (and use quota) on every plain `pytest`.
"""
import pytest


def pytest_collection_modifyitems(config, items):
    if "live" in (config.getoption("-m") or ""):
        return
    skip = pytest.mark.skip(reason="Live test: run with `pytest -m live` and GEMINI_API_KEY set.")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip)
