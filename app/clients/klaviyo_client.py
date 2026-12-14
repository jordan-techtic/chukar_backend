"""
Klaviyo marketing metrics client adapter (Klaviyo REST API, ``revision`` header).

Endpoints used:
- ``GET  /api/campaigns/`` (email channel) to map our ``campaign_code`` values to Klaviyo
  campaign ids. A Klaviyo campaign matches a code when the code appears in its name
  (case-insensitive). The list is fetched once per client instance and cached.
- ``POST /api/campaign-values-reports/`` for opens/clicks/conversions/revenue
  (``conversion_value``) and recipients/bounced/unsubscribes, in one batched request
  per (statistics, timeframe) for all requested campaign ids.

Contract: when ``KLAVIYO_API_KEY`` (or the conversion metric id needed for revenue) is
missing, methods raise :class:`IntegrationNotConfigured`. Vendor failures raise
``IntegrationHTTPError`` / ``IntegrationTimeout`` / ``IntegrationResponseError``.
Zeros are only ever returned when Klaviyo itself reported zeros.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from app.clients.errors import IntegrationNotConfigured, IntegrationResponseError
from app.clients.http import build_timeout, request_with_retries
from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

INTEGRATION = "klaviyo"
CAMPAIGNS_PATH = "/api/campaigns/"
CAMPAIGN_VALUES_REPORT_PATH = "/api/campaign-values-reports/"
_MAX_CAMPAIGN_PAGES = 20
_PERFORMANCE_STATS = ("opens", "clicks", "conversions", "conversion_value")
_AUDIENCE_STATS = ("recipients", "bounced", "unsubscribes")


@dataclass(frozen=True)
class EmailPerformanceMetrics:
    """Email performance metrics for a campaign or year (as reported by Klaviyo)."""

    opens: int
    clicks: int
    conversions: int
    revenue: str


@dataclass(frozen=True)
class AudienceBreakdownMetrics:
    """Audience breakdown metrics (as reported by Klaviyo)."""

    total_recipients: int
    bounced: int
    unsubscribed: int


def _year_timeframe(year: int) -> dict[str, str]:
    start = datetime(year, 1, 1, tzinfo=UTC)
    end = datetime(year + 1, 1, 1, tzinfo=UTC)
    return {"start": start.isoformat(), "end": end.isoformat()}


def _to_decimal(value: Any) -> Decimal:
    try:
        return Decimal(str(value if value is not None else 0))
    except (InvalidOperation, ValueError) as exc:
        raise IntegrationResponseError(INTEGRATION, f"non-numeric statistic {value!r}") from exc


class KlaviyoClient:
    """Encapsulates Klaviyo API access. One instance per request (it caches lookups)."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        http_client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._settings = settings or get_settings()
        self._http_client = http_client
        self._sleep = sleep
        self._campaign_names: dict[str, str] | None = None  # id -> name
        self._report_cache: dict[str, dict[str, dict[str, Decimal]]] = {}

    # ------------------------------------------------------------------ plumbing

    @property
    def is_configured(self) -> bool:
        """True when an API key is set."""
        return bool(self._settings.klaviyo_api_key)

    def _require_api_key(self) -> None:
        if not self._settings.klaviyo_api_key:
            raise IntegrationNotConfigured(INTEGRATION, "KLAVIYO_API_KEY")

    def _require_conversion_metric(self) -> str:
        metric_id = self._settings.klaviyo_conversion_metric_id
        if not metric_id:
            raise IntegrationNotConfigured(INTEGRATION, "KLAVIYO_CONVERSION_METRIC_ID")
        return metric_id

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Klaviyo-API-Key {self._settings.klaviyo_api_key}",
            "revision": self._settings.klaviyo_api_revision,
            "accept": "application/vnd.api+json",
            "content-type": "application/vnd.api+json",
        }

    def _request(self, method: str, url: str, **kwargs: Any) -> dict[str, Any]:
        own_client = self._http_client is None
        client = self._http_client or httpx.Client(timeout=build_timeout(self._settings))
        try:
            response = request_with_retries(
                client,
                method,
                url,
                integration=INTEGRATION,
                max_retries=self._settings.integration_max_retries,
                backoff_seconds=self._settings.integration_retry_backoff_seconds,
                sleep=self._sleep,
                headers=self._headers(),
                timeout=build_timeout(self._settings),
                **kwargs,
            )
        finally:
            if own_client:
                client.close()
        try:
            body = response.json()
        except ValueError as exc:
            raise IntegrationResponseError(INTEGRATION, "response is not JSON") from exc
        if not isinstance(body, dict):
            raise IntegrationResponseError(INTEGRATION, "unexpected response shape")
        return body

    def _url(self, path: str) -> str:
        return self._settings.klaviyo_base_url.rstrip("/") + path

    # ----------------------------------------------------------- campaign lookup

    def _list_email_campaigns(self) -> dict[str, str]:
        """Return {campaign_id: name} for email campaigns (cached per instance)."""
        if self._campaign_names is not None:
            return self._campaign_names
        names: dict[str, str] = {}
        url: str | None = self._url(CAMPAIGNS_PATH)
        params: dict[str, str] | None = {
            "filter": "equals(messages.channel,'email')",
            "fields[campaign]": "name",
        }
        pages = 0
        while url and pages < _MAX_CAMPAIGN_PAGES:
            body = self._request("GET", url, params=params)
            for item in body.get("data") or []:
                campaign_id = item.get("id")
                name = (item.get("attributes") or {}).get("name") or ""
                if campaign_id:
                    names[str(campaign_id)] = str(name)
            url = (body.get("links") or {}).get("next")
            params = None  # the next link already carries the query string
            pages += 1
        self._campaign_names = names
        return names

    def resolve_campaign_ids(self, campaign_codes: Iterable[str]) -> dict[str, list[str]]:
        """Map each campaign code to the Klaviyo email campaign ids whose name contains it."""
        self._require_api_key()
        codes = {code.strip() for code in campaign_codes if code and code.strip()}
        if not codes:
            return {}
        campaigns = self._list_email_campaigns()
        resolved: dict[str, list[str]] = {}
        for code in codes:
            needle = code.lower()
            ids = [cid for cid, name in campaigns.items() if needle in name.lower()]
            if ids:
                resolved[code] = sorted(ids)
        return resolved

    # ------------------------------------------------------------------- reports

    def _campaign_values(
        self,
        *,
        statistics: tuple[str, ...],
        timeframe: dict[str, str],
        campaign_ids: list[str] | None,
    ) -> dict[str, dict[str, Decimal]]:
        """Return {campaign_id: {statistic: value}} from one campaign-values report."""
        attributes: dict[str, Any] = {
            "statistics": list(statistics),
            "timeframe": timeframe,
            "conversion_metric_id": self._require_conversion_metric(),
        }
        if campaign_ids is not None:
            if not campaign_ids:
                return {}
            attributes["filter"] = f"contains-any(campaign_id,{json.dumps(sorted(campaign_ids))})"
        cache_key = json.dumps(attributes, sort_keys=True)
        if cache_key in self._report_cache:
            return self._report_cache[cache_key]

        body = self._request(
            "POST",
            self._url(CAMPAIGN_VALUES_REPORT_PATH),
            json={"data": {"type": "campaign-values-report", "attributes": attributes}},
        )
        try:
            results = body["data"]["attributes"]["results"]
        except (KeyError, TypeError) as exc:
            raise IntegrationResponseError(INTEGRATION, "report missing results") from exc
        out: dict[str, dict[str, Decimal]] = {}
        for row in results or []:
            campaign_id = str((row.get("groupings") or {}).get("campaign_id") or "")
            stats = row.get("statistics") or {}
            bucket = out.setdefault(campaign_id, {name: Decimal("0") for name in statistics})
            for name in statistics:
                bucket[name] += _to_decimal(stats.get(name))
        self._report_cache[cache_key] = out
        return out

    @staticmethod
    def _sum(rows: Iterable[dict[str, Decimal]], statistic: str) -> Decimal:
        return sum((row.get(statistic, Decimal("0")) for row in rows), Decimal("0"))

    def fetch_email_performance(
        self,
        *,
        year: int | None,
        campaign_code: str | None,
    ) -> EmailPerformanceMetrics | None:
        """
        Email performance for a calendar year, optionally restricted to one campaign code.

        Returns None when ``campaign_code`` matches no Klaviyo email campaign.
        """
        self._require_api_key()
        self._require_conversion_metric()
        target_year = year if year is not None else datetime.now(tz=UTC).year
        campaign_ids: list[str] | None = None
        if campaign_code:
            resolved = self.resolve_campaign_ids([campaign_code])
            campaign_ids = resolved.get(campaign_code.strip())
            if not campaign_ids:
                return None
        report = self._campaign_values(
            statistics=_PERFORMANCE_STATS,
            timeframe=_year_timeframe(target_year),
            campaign_ids=campaign_ids,
        )
        rows = list(report.values())
        return EmailPerformanceMetrics(
            opens=int(self._sum(rows, "opens")),
            clicks=int(self._sum(rows, "clicks")),
            conversions=int(self._sum(rows, "conversions")),
            revenue=f"{self._sum(rows, 'conversion_value').quantize(Decimal('0.01'))}",
        )

    def fetch_audience_breakdown(self, *, campaign_code: str) -> AudienceBreakdownMetrics | None:
        """Recipients/bounces/unsubscribes over the last 365 days; None for unknown codes."""
        self._require_api_key()
        self._require_conversion_metric()
        resolved = self.resolve_campaign_ids([campaign_code])
        campaign_ids = resolved.get(campaign_code.strip())
        if not campaign_ids:
            return None
        report = self._campaign_values(
            statistics=_AUDIENCE_STATS,
            timeframe={"key": "last_365_days"},
            campaign_ids=campaign_ids,
        )
        rows = list(report.values())
        return AudienceBreakdownMetrics(
            total_recipients=int(self._sum(rows, "recipients")),
            bounced=int(self._sum(rows, "bounced")),
            unsubscribed=int(self._sum(rows, "unsubscribes")),
        )

    def fetch_campaign_revenue(
        self,
        campaign_codes: Iterable[str],
        *,
        year: int,
    ) -> dict[str, Decimal]:
        """
        Batched revenue lookup: {campaign_code: revenue} for one calendar year.

        Makes one campaign list call (cached) plus one report call for all codes.
        Codes with no matching Klaviyo campaign are absent from the result.
        """
        self._require_api_key()
        self._require_conversion_metric()
        resolved = self.resolve_campaign_ids(campaign_codes)
        if not resolved:
            return {}
        all_ids = sorted({cid for ids in resolved.values() for cid in ids})
        report = self._campaign_values(
            statistics=("conversion_value",),
            timeframe=_year_timeframe(year),
            campaign_ids=all_ids,
        )
        revenue: dict[str, Decimal] = {}
        for code, ids in resolved.items():
            revenue[code] = self._sum(
                (report[cid] for cid in ids if cid in report),
                "conversion_value",
            ).quantize(Decimal("0.01"))
        return revenue
