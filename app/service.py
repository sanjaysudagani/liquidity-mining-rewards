from __future__ import annotations

from collections import Counter, deque
from datetime import datetime, timezone
from decimal import Decimal
import time

from app.config import Settings
from app.metrics import REQUESTS_TOTAL, REQUEST_LATENCY_MS
from app.models import CampaignConfig, ServiceConfig

COMPOUNDING_PERIODS = {
    "none": 1,
    "daily": 365,
    "weekly": 52,
    "monthly": 12,
}


class LiquidityMiningError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class LiquidityMiningService:
    def __init__(self, settings: Settings, service_config: ServiceConfig) -> None:
        self.settings = settings
        self.service_config = service_config
        self.started_at = time.time()
        self.request_totals: Counter[str] = Counter()
        self.recent_requests: deque[dict] = deque(maxlen=25)

    def health(self) -> dict:
        return {
            "status": "running",
            "service": self.settings.service_name,
            "configured_campaigns": len(self.service_config.campaigns_by_id),
        }

    def describe_state(self) -> dict:
        return {
            "service": self.settings.service_name,
            "started_at": _utc_now_iso(self.started_at),
            "uptime_seconds": round(time.time() - self.started_at, 3),
            "configured_campaigns": len(self.service_config.campaigns_by_id),
            "request_totals": dict(self.request_totals),
            "recent_requests": list(self.recent_requests),
        }

    def list_campaigns(self) -> list[dict]:
        return [
            campaign.to_dict()
            for campaign in self.service_config.campaigns_by_id.values()
        ]

    def get_campaign(self, campaign_id: str) -> dict:
        return self._get_campaign(campaign_id).to_dict()

    def preview(
        self,
        campaign_id: str,
        principal_usd: Decimal,
        days: int,
        compound_frequency: str,
    ) -> dict:
        principal_usd = _as_decimal(principal_usd)
        frequency = self._validate_projection_inputs(
            principal_usd, days, compound_frequency
        )
        campaign = self._get_campaign(campaign_id)
        self._validate_minimum_principal(campaign, principal_usd)

        return self._measure(
            campaign.campaign_id,
            "preview",
            lambda: self._build_preview(
                campaign=campaign,
                principal_usd=principal_usd,
                days=days,
                compound_frequency=frequency,
            ),
        )

    def compare(
        self,
        campaign_ids: str,
        principal_usd: Decimal,
        days: int,
        compound_frequency: str,
    ) -> dict:
        principal_usd = _as_decimal(principal_usd)
        frequency = self._validate_projection_inputs(
            principal_usd, days, compound_frequency
        )
        requested_ids = [
            item.strip() for item in campaign_ids.split(",") if item.strip()
        ]
        if not requested_ids:
            raise LiquidityMiningError(
                status_code=400,
                detail="campaign_ids must contain at least one campaign",
            )

        campaigns = [self._get_campaign(campaign_id) for campaign_id in requested_ids]
        for campaign in campaigns:
            self._validate_minimum_principal(campaign, principal_usd)

        return self._measure(
            "compare",
            "compare",
            lambda: self._build_compare(
                campaigns=campaigns,
                principal_usd=principal_usd,
                days=days,
                compound_frequency=frequency,
            ),
        )

    def plan_budget(
        self,
        campaign_id: str,
        reward_budget_tokens: Decimal,
        days: int,
        expected_tvl_usd: Decimal,
    ) -> dict:
        reward_budget_tokens = _as_decimal(reward_budget_tokens)
        expected_tvl_usd = _as_decimal(expected_tvl_usd)
        if reward_budget_tokens <= 0:
            raise LiquidityMiningError(
                status_code=400, detail="reward_budget_tokens must be positive"
            )
        if expected_tvl_usd <= 0:
            raise LiquidityMiningError(
                status_code=400, detail="expected_tvl_usd must be positive"
            )
        if days <= 0:
            raise LiquidityMiningError(status_code=400, detail="days must be positive")

        campaign = self._get_campaign(campaign_id)
        return self._measure(
            campaign.campaign_id,
            "budget",
            lambda: self._build_budget(
                campaign=campaign,
                reward_budget_tokens=reward_budget_tokens,
                days=days,
                expected_tvl_usd=expected_tvl_usd,
            ),
        )

    def _build_preview(
        self,
        campaign: CampaignConfig,
        principal_usd: Decimal,
        days: int,
        compound_frequency: str,
    ) -> dict:
        periods = COMPOUNDING_PERIODS[compound_frequency]
        apr_fraction = campaign.base_apr / Decimal("100")
        lp_tokens = principal_usd / campaign.lp_token_price_usd

        if compound_frequency == "none":
            gross_reward_usd = (
                principal_usd * apr_fraction * Decimal(days) / Decimal("365")
            )
            effective_apy = apr_fraction
        else:
            period_rate = apr_fraction / Decimal(periods)
            exponent = Decimal(periods) * Decimal(days) / Decimal("365")
            growth_factor = (Decimal("1") + period_rate) ** exponent
            gross_reward_usd = principal_usd * (growth_factor - Decimal("1"))
            effective_apy = (Decimal("1") + period_rate) ** Decimal(periods) - Decimal(
                "1"
            )

        platform_fee_usd = (
            gross_reward_usd * Decimal(campaign.platform_fee_bps) / Decimal("10000")
        )
        impermanent_loss_usd = (
            principal_usd * Decimal(campaign.estimated_il_bps) / Decimal("10000")
        )
        net_reward_usd = gross_reward_usd - platform_fee_usd - impermanent_loss_usd
        reward_tokens = net_reward_usd / campaign.reward_token_price_usd
        ending_position_usd = principal_usd + net_reward_usd
        can_exit = days >= campaign.lock_days

        return {
            "campaign": campaign.to_dict(),
            "principal_usd": float(principal_usd),
            "lp_tokens": float(lp_tokens),
            "days": days,
            "compound_frequency": compound_frequency,
            "effective_apy_percent": float(effective_apy * Decimal("100")),
            "gross_reward_usd": float(gross_reward_usd),
            "platform_fee_usd": float(platform_fee_usd),
            "impermanent_loss_usd": float(impermanent_loss_usd),
            "net_reward_usd": float(net_reward_usd),
            "net_reward_tokens": float(reward_tokens),
            "ending_position_usd": float(ending_position_usd),
            "position_status": "matured" if can_exit else "locked",
            "days_until_unlock": 0 if can_exit else campaign.lock_days - days,
            "assumptions": {
                "platform_fee_bps": campaign.platform_fee_bps,
                "estimated_il_bps": campaign.estimated_il_bps,
                "reward_token_price_usd": float(campaign.reward_token_price_usd),
            },
        }

    def _build_compare(
        self,
        campaigns: list[CampaignConfig],
        principal_usd: Decimal,
        days: int,
        compound_frequency: str,
    ) -> dict:
        results = [
            self._build_preview(
                campaign=campaign,
                principal_usd=principal_usd,
                days=days,
                compound_frequency=compound_frequency,
            )
            for campaign in campaigns
        ]
        ranked = sorted(
            results, key=lambda item: item["ending_position_usd"], reverse=True
        )
        return {
            "principal_usd": float(principal_usd),
            "days": days,
            "compound_frequency": compound_frequency,
            "ranked_results": ranked,
            "best_campaign_id": ranked[0]["campaign"]["campaign_id"],
        }

    def _build_budget(
        self,
        campaign: CampaignConfig,
        reward_budget_tokens: Decimal,
        days: int,
        expected_tvl_usd: Decimal,
    ) -> dict:
        reward_budget_usd = reward_budget_tokens * campaign.reward_token_price_usd
        annualized_apr = (
            reward_budget_usd
            / expected_tvl_usd
            * Decimal("365")
            / Decimal(days)
            * Decimal("100")
        )
        net_apr_after_fees = annualized_apr * (
            Decimal("1") - Decimal(campaign.platform_fee_bps) / Decimal("10000")
        )
        daily_reward_tokens = reward_budget_tokens / Decimal(days)
        reward_tokens_per_1000_usd = (
            reward_budget_tokens / expected_tvl_usd * Decimal("1000")
        )

        return {
            "campaign": campaign.to_dict(),
            "reward_budget_tokens": float(reward_budget_tokens),
            "reward_budget_usd": float(reward_budget_usd),
            "days": days,
            "expected_tvl_usd": float(expected_tvl_usd),
            "annualized_apr_percent": float(annualized_apr),
            "net_apr_after_fees_percent": float(net_apr_after_fees),
            "daily_reward_tokens": float(daily_reward_tokens),
            "reward_tokens_per_1000_usd": float(reward_tokens_per_1000_usd),
            "recommended_operational_checks": [
                "Track daily TVL changes against the emission budget.",
                "Review LP token price drift and impermanent loss assumptions weekly.",
                "Alert on reward token price volatility before changing emissions.",
            ],
        }

    def _validate_projection_inputs(
        self, principal_usd: Decimal, days: int, compound_frequency: str
    ) -> str:
        if principal_usd <= 0:
            raise LiquidityMiningError(
                status_code=400, detail="principal_usd must be positive"
            )
        if days <= 0:
            raise LiquidityMiningError(status_code=400, detail="days must be positive")
        frequency = compound_frequency.lower()
        if frequency not in COMPOUNDING_PERIODS:
            raise LiquidityMiningError(
                status_code=400,
                detail="compound_frequency must be one of none, daily, weekly, monthly",
            )
        return frequency

    def _validate_minimum_principal(
        self, campaign: CampaignConfig, principal_usd: Decimal
    ) -> None:
        if principal_usd < campaign.minimum_principal_usd:
            raise LiquidityMiningError(
                status_code=400,
                detail=f"principal_usd must be at least {campaign.minimum_principal_usd} for {campaign.campaign_id}",
            )

    def _measure(self, campaign_id: str, operation: str, callback):
        started_at = time.perf_counter()
        try:
            payload = callback()
            elapsed_ms = round((time.perf_counter() - started_at) * 1000, 3)
            REQUESTS_TOTAL.labels(
                campaign_id=campaign_id, operation=operation, outcome="success"
            ).inc()
            REQUEST_LATENCY_MS.labels(operation=operation).observe(elapsed_ms)
            self._record(campaign_id, operation, "success", elapsed_ms)
            return payload
        except LiquidityMiningError:
            raise
        except ValueError as exc:
            elapsed_ms = round((time.perf_counter() - started_at) * 1000, 3)
            REQUESTS_TOTAL.labels(
                campaign_id=campaign_id, operation=operation, outcome="error"
            ).inc()
            REQUEST_LATENCY_MS.labels(operation=operation).observe(elapsed_ms)
            self._record(campaign_id, operation, "error", elapsed_ms)
            raise LiquidityMiningError(status_code=400, detail=str(exc)) from exc

    def _record(
        self, campaign_id: str, operation: str, outcome: str, latency_ms: float
    ) -> None:
        key = f"{campaign_id}:{operation}:{outcome}"
        self.request_totals[key] += 1
        self.recent_requests.appendleft(
            {
                "timestamp": _utc_now_iso(),
                "campaign_id": campaign_id,
                "operation": operation,
                "outcome": outcome,
                "latency_ms": latency_ms,
            }
        )

    def _get_campaign(self, campaign_id: str) -> CampaignConfig:
        campaign = self.service_config.campaigns_by_id.get(campaign_id)
        if campaign is None:
            raise LiquidityMiningError(
                status_code=404, detail=f"Unknown campaign: {campaign_id}"
            )
        return campaign


def _utc_now_iso(timestamp: float | None = None) -> str:
    if timestamp is None:
        value = datetime.now(timezone.utc)
    else:
        value = datetime.fromtimestamp(timestamp, tz=timezone.utc)
    return value.isoformat()


def _as_decimal(value: Decimal | int | float | str) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))
