"""Shared test fixtures — stub external SDKs that aren't installed in CI."""

from __future__ import annotations

import sys
from unittest.mock import MagicMock

import pytest

# External modules that tools import lazily. These may not be installed in the
# test environment; we stub them with MagicMock so imports don't fail and tests
# can configure their behavior.
_EXTERNAL_MODULES = [
    "requests",
    "boto3",
    "prometheus_api_client",
    "grafana_client",
    "slack_sdk",
    "slack_sdk.errors",
    "sendgrid",
    "sendgrid.helpers",
    "sendgrid.helpers.mail",
    "github",
    "notion_client",
    "google",
    "google.cloud",
    "google.cloud.bigquery",
]


@pytest.fixture(autouse=True)
def stub_external_sdks(monkeypatch):
    """Inject MagicMock stubs for external SDKs into sys.modules.

    Runs for every unit test. Always replaces (even if the real module is
    installed) so tests can configure mock behavior without hitting real APIs.
    """
    for name in _EXTERNAL_MODULES:
        monkeypatch.setitem(sys.modules, name, MagicMock())

    # slack_sdk.errors.SlackApiError needs to be a real exception class for
    # except clauses. We set a real class after the stub is in place.
    class _SlackApiError(Exception):
        def __init__(self, message="", response=None):
            super().__init__(message)
            self.response = response or {}

    sys.modules["slack_sdk.errors"].SlackApiError = _SlackApiError
    sys.modules["slack_sdk"].errors = sys.modules["slack_sdk.errors"]

    # Wire submodule attributes so `from google.cloud import bigquery` works.
    sys.modules["google.cloud"].bigquery = sys.modules["google.cloud.bigquery"]
    sys.modules["google"].cloud = sys.modules["google.cloud"]
    sys.modules["sendgrid"].helpers = sys.modules["sendgrid.helpers"]
    sys.modules["sendgrid.helpers"].mail = sys.modules["sendgrid.helpers.mail"]

    yield


@pytest.fixture
def mock_requests():
    """Access the stubbed `requests` module."""
    return sys.modules["requests"]


@pytest.fixture
def mock_boto3():
    """Access the stubbed `boto3` module."""
    return sys.modules["boto3"]


@pytest.fixture
def mock_prometheus():
    """Access the stubbed `prometheus_api_client` module."""
    return sys.modules["prometheus_api_client"]


@pytest.fixture
def mock_grafana():
    """Access the stubbed `grafana_client` module."""
    return sys.modules["grafana_client"]


@pytest.fixture
def mock_slack():
    """Access the stubbed `slack_sdk` module."""
    return sys.modules["slack_sdk"]


@pytest.fixture
def mock_sendgrid():
    """Access the stubbed `sendgrid` module."""
    return sys.modules["sendgrid"]


@pytest.fixture
def mock_github():
    """Access the stubbed `github` module."""
    return sys.modules["github"]


@pytest.fixture
def mock_bigquery():
    """Access the stubbed `google.cloud.bigquery` module."""
    return sys.modules["google.cloud.bigquery"]
