"""SendGrid and Klaviyo clients over httpx.MockTransport (no real network)."""

from __future__ import annotations

import json
import logging
from decimal import Decimal

import httpx
import pytest

from app.clients.errors import (
    IntegrationHTTPError,
    IntegrationNotConfigured,
    IntegrationResponseError,
    IntegrationTimeout,
)
from app.clients.http import mask_email
from app.clients.klaviyo_client import KlaviyoClient
from app.clients.sendgrid_client import SendGridClient
from app.core.config import Settings, get_settings


@pytest.fixture(autouse=True)
def _real_client_methods(_mock_third_party_services: None, mocker) -> None:  # type: ignore[no-untyped-def]
    """Undo the conftest_marketing method stubs so the real clients run (network stays blocked)."""
    mocker.stopall()


def _settings(**overrides: object) -> Settings:
    base = {
        "sendgrid_api_key": "SG.test-key",
        "sendgrid_from_email": "noreply@example.com",
        "sendgrid_base_url": "https://sendgrid.test",
        "sendgrid_activity_notification_recipients": "a@example.com, b@example.com",
        "klaviyo_api_key": "pk_test",
        "klaviyo_base_url": "https://klaviyo.test",
        "klaviyo_api_revision": "2024-10-15",
        "klaviyo_conversion_metric_id": "METRIC1",
        "integration_max_retries": 2,
        "integration_retry_backoff_seconds": 0.5,
    }
    base.update(overrides)
    return get_settings().model_copy(update=base)


class _Recorder:
    """MockTransport handler that replays queued responses and records requests."""

    def __init__(self, *responses: httpx.Response | Exception) -> None:
        self._responses = list(responses)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def _http(recorder: _Recorder) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(recorder))


# ------------------------------------------------------------------ helpers


def test_mask_email() -> None:
    assert mask_email("jane.doe@example.com") == "j***@example.com"
    assert mask_email(None) == "***"
    assert mask_email("not-an-email") == "***"


# ------------------------------------------------------------------ SendGrid


def test_sendgrid_not_configured_raises_and_sends_nothing() -> None:
    recorder = _Recorder()
    client = SendGridClient(_settings(sendgrid_api_key=None), http_client=_http(recorder))
    assert client.is_configured is False
    with pytest.raises(IntegrationNotConfigured):
        client.send_user_invite_email(to_email="x@example.com", management_role="User")
    assert recorder.requests == []


def test_sendgrid_missing_notification_recipients_is_not_configured() -> None:
    recorder = _Recorder()
    client = SendGridClient(
        _settings(sendgrid_activity_notification_recipients=None),
        http_client=_http(recorder),
    )
    with pytest.raises(IntegrationNotConfigured):
        client.send_activity_email_notification(activity_name="A", notes="n")
    assert recorder.requests == []


def test_sendgrid_invite_posts_v3_mail_send_and_masks_email(
    caplog: pytest.LogCaptureFixture,
) -> None:
    recorder = _Recorder(httpx.Response(202))
    client = SendGridClient(_settings(), http_client=_http(recorder))
    with caplog.at_level(logging.INFO, logger="app.clients.sendgrid_client"):
        ok = client.send_user_invite_email(
            to_email="jane.doe@example.com",
            management_role="Admin",
            invite_url="https://app.example.com/invite?t=abc",
        )
    assert ok is True
    (request,) = recorder.requests
    assert request.method == "POST"
    assert str(request.url) == "https://sendgrid.test/v3/mail/send"
    assert request.headers["Authorization"] == "Bearer SG.test-key"
    payload = json.loads(request.content)
    assert payload["personalizations"][0]["to"] == [{"email": "jane.doe@example.com"}]
    assert payload["from"]["email"] == "noreply@example.com"
    assert "https://app.example.com/invite?t=abc" in payload["content"][0]["value"]
    assert "jane.doe@example.com" not in caplog.text
    assert "j***@example.com" in caplog.text


def test_sendgrid_retries_429_and_5xx_with_backoff() -> None:
    recorder = _Recorder(
        httpx.Response(429, headers={"Retry-After": "1"}),
        httpx.Response(503),
        httpx.Response(202),
    )
    sleeps: list[float] = []
    client = SendGridClient(_settings(), http_client=_http(recorder), sleep=sleeps.append)
    assert client.send_activity_email_notification(activity_name="Launch", notes="x") is True
    assert len(recorder.requests) == 3
    assert sleeps == [1.0, 1.0]  # Retry-After honoured, then base * 2**1


def test_sendgrid_gives_up_after_max_retries() -> None:
    recorder = _Recorder(httpx.Response(500), httpx.Response(500), httpx.Response(500))
    client = SendGridClient(_settings(), http_client=_http(recorder), sleep=lambda _s: None)
    with pytest.raises(IntegrationHTTPError) as excinfo:
        client.send_user_invite_email(to_email="x@example.com", management_role="User")
    assert excinfo.value.status_code == 500
    assert len(recorder.requests) == 3


def test_sendgrid_does_not_retry_client_errors() -> None:
    recorder = _Recorder(httpx.Response(400, json={"errors": [{"message": "bad"}]}))
    client = SendGridClient(_settings(), http_client=_http(recorder), sleep=lambda _s: None)
    with pytest.raises(IntegrationHTTPError) as excinfo:
        client.send_user_invite_email(to_email="x@example.com", management_role="User")
    assert excinfo.value.status_code == 400
    assert len(recorder.requests) == 1


def test_sendgrid_timeout_raises_typed_error() -> None:
    timeout = httpx.ReadTimeout("slow")
    recorder = _Recorder(timeout, timeout, timeout)
    client = SendGridClient(_settings(), http_client=_http(recorder), sleep=lambda _s: None)
    with pytest.raises(IntegrationTimeout):
        client.send_user_invite_email(to_email="x@example.com", management_role="User")
    assert len(recorder.requests) == 3


# ------------------------------------------------------------------ Klaviyo


def _campaigns_page(*items: tuple[str, str], next_url: str | None = None) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "data": [{"id": cid, "attributes": {"name": name}} for cid, name in items],
            "links": {"next": next_url},
        },
    )


def _report(rows: list[tuple[str, dict[str, float]]]) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "data": {
                "attributes": {
                    "results": [
                        {"groupings": {"campaign_id": cid}, "statistics": stats}
                        for cid, stats in rows
                    ]
                }
            }
        },
    )


def test_klaviyo_not_configured_raises() -> None:
    recorder = _Recorder()
    client = KlaviyoClient(_settings(klaviyo_api_key=None), http_client=_http(recorder))
    with pytest.raises(IntegrationNotConfigured):
        client.fetch_email_performance(year=2023, campaign_code=None)
    with pytest.raises(IntegrationNotConfigured):
        client.fetch_campaign_revenue(["C1"], year=2023)
    assert recorder.requests == []


def test_klaviyo_missing_conversion_metric_is_not_configured() -> None:
    client = KlaviyoClient(
        _settings(klaviyo_conversion_metric_id=None), http_client=_http(_Recorder())
    )
    with pytest.raises(IntegrationNotConfigured):
        client.fetch_audience_breakdown(campaign_code="C1")


def test_klaviyo_sends_revision_header_and_sums_report() -> None:
    recorder = _Recorder(
        _campaigns_page(("k1", "Fall C1-M9 blast"), ("k2", "Other")),
        _report([("k1", {"opens": 10, "clicks": 4, "conversions": 2, "conversion_value": 99.5})]),
    )
    client = KlaviyoClient(_settings(), http_client=_http(recorder))
    metrics = client.fetch_email_performance(year=2023, campaign_code="c1-m9")
    assert metrics is not None
    assert (metrics.opens, metrics.clicks, metrics.conversions) == (10, 4, 2)
    assert metrics.revenue == "99.50"
    for request in recorder.requests:
        assert request.headers["revision"] == "2024-10-15"
        assert request.headers["Authorization"] == "Klaviyo-API-Key pk_test"
    body = json.loads(recorder.requests[1].content)
    assert "k1" in body["data"]["attributes"]["filter"]
    assert body["data"]["attributes"]["conversion_metric_id"] == "METRIC1"


def test_klaviyo_unknown_campaign_returns_none_not_zeros() -> None:
    recorder = _Recorder(_campaigns_page(("k1", "Something else")))
    client = KlaviyoClient(_settings(), http_client=_http(recorder))
    assert client.fetch_audience_breakdown(campaign_code="C9") is None
    assert len(recorder.requests) == 1  # no report call


def test_klaviyo_campaign_revenue_is_batched_and_cached() -> None:
    recorder = _Recorder(
        _campaigns_page(("k1", "C1 launch"), next_url="https://klaviyo.test/api/campaigns/?page=2"),
        _campaigns_page(("k2", "C2 promo"), ("k3", "C2 resend")),
        _report(
            [
                ("k1", {"conversion_value": 10}),
                ("k2", {"conversion_value": 5.25}),
                ("k3", {"conversion_value": 1}),
            ]
        ),
    )
    client = KlaviyoClient(_settings(), http_client=_http(recorder))
    revenue = client.fetch_campaign_revenue(["C1", "C2", "C3"], year=2023)
    assert revenue == {"C1": Decimal("10.00"), "C2": Decimal("6.25")}
    assert len(recorder.requests) == 3  # 2 campaign pages + 1 batched report
    # Same request again: served from the per-instance caches.
    assert client.fetch_campaign_revenue(["C1", "C2"], year=2023) == revenue
    assert len(recorder.requests) == 3


def test_klaviyo_retries_then_raises_http_error() -> None:
    recorder = _Recorder(httpx.Response(502), httpx.Response(502), httpx.Response(502))
    client = KlaviyoClient(_settings(), http_client=_http(recorder), sleep=lambda _s: None)
    with pytest.raises(IntegrationHTTPError):
        client.fetch_campaign_revenue(["C1"], year=2023)
    assert len(recorder.requests) == 3


def test_klaviyo_malformed_report_raises_response_error() -> None:
    recorder = _Recorder(
        _campaigns_page(("k1", "C1")),
        httpx.Response(200, json={"data": {}}),
    )
    client = KlaviyoClient(_settings(), http_client=_http(recorder))
    with pytest.raises(IntegrationResponseError):
        client.fetch_campaign_revenue(["C1"], year=2023)
