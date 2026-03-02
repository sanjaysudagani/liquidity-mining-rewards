from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import json
import os
from pathlib import Path

from dotenv import load_dotenv

from app.models import CampaignConfig, ServiceConfig


@dataclass(frozen=True)
class Settings:
    service_name: str
    app_host: str
    app_port: int
    log_level: str
    campaign_config_path: str


def load_settings() -> Settings:
    load_dotenv()
    return Settings(
        service_name=os.getenv("SERVICE_NAME", "liquidity-mining-rewards"),
        app_host=os.getenv("APP_HOST", "0.0.0.0"),
        app_port=int(os.getenv("APP_PORT", "8000")),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        campaign_config_path=os.getenv("CAMPAIGN_CONFIG_PATH", "config/campaigns.json"),
    )


def load_service_config(settings: Settings) -> ServiceConfig:
    config_path = Path(settings.campaign_config_path)
    payload = json.loads(config_path.read_text(encoding="utf-8"))
    campaigns = [
        CampaignConfig(
            campaign_id=item["campaign_id"],
            protocol=item["protocol"],
            chain=item["chain"],
            lp_token_symbol=item["lp_token_symbol"],
            reward_token_symbol=item["reward_token_symbol"],
            lp_token_price_usd=Decimal(str(item["lp_token_price_usd"])),
            reward_token_price_usd=Decimal(str(item["reward_token_price_usd"])),
            base_apr=Decimal(str(item["base_apr"])),
            platform_fee_bps=int(item["platform_fee_bps"]),
            estimated_il_bps=int(item["estimated_il_bps"]),
            lock_days=int(item["lock_days"]),
            minimum_principal_usd=Decimal(str(item["minimum_principal_usd"])),
            notes=item.get("notes", ""),
        )
        for item in payload.get("campaigns", [])
    ]
    return ServiceConfig(
        campaigns_by_id={campaign.campaign_id: campaign for campaign in campaigns}
    )
