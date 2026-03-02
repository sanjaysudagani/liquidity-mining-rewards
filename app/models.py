from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class CampaignConfig:
    campaign_id: str
    protocol: str
    chain: str
    lp_token_symbol: str
    reward_token_symbol: str
    lp_token_price_usd: Decimal
    reward_token_price_usd: Decimal
    base_apr: Decimal
    platform_fee_bps: int
    estimated_il_bps: int
    lock_days: int
    minimum_principal_usd: Decimal
    notes: str

    def to_dict(self) -> dict:
        return {
            "campaign_id": self.campaign_id,
            "protocol": self.protocol,
            "chain": self.chain,
            "lp_token_symbol": self.lp_token_symbol,
            "reward_token_symbol": self.reward_token_symbol,
            "lp_token_price_usd": float(self.lp_token_price_usd),
            "reward_token_price_usd": float(self.reward_token_price_usd),
            "base_apr": float(self.base_apr),
            "platform_fee_bps": self.platform_fee_bps,
            "estimated_il_bps": self.estimated_il_bps,
            "lock_days": self.lock_days,
            "minimum_principal_usd": float(self.minimum_principal_usd),
            "notes": self.notes,
        }


@dataclass(frozen=True)
class ServiceConfig:
    campaigns_by_id: dict[str, CampaignConfig]
