from __future__ import annotations

import argparse
from decimal import Decimal
import json
from pathlib import Path

from app.config import load_service_config, load_settings
from app.service import LiquidityMiningService


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate public sample liquidity mining plans."
    )
    parser.add_argument(
        "--output",
        default="data/sample-reward-plans.json",
        help="Path to the JSON report file to write.",
    )
    args = parser.parse_args()

    settings = load_settings()
    service = LiquidityMiningService(
        settings=settings,
        service_config=load_service_config(settings),
    )

    report = {
        "service": settings.service_name,
        "preview": service.preview(
            campaign_id="base-eth-usdc",
            principal_usd=Decimal("5000"),
            days=90,
            compound_frequency="weekly",
        ),
        "comparison": service.compare(
            campaign_ids="base-eth-usdc,arbitrum-stable-usdc,polygon-gov-usdc",
            principal_usd=Decimal("5000"),
            days=120,
            compound_frequency="weekly",
        ),
        "budget": service.plan_budget(
            campaign_id="base-eth-usdc",
            reward_budget_tokens=Decimal("75000"),
            days=90,
            expected_tvl_usd=Decimal("1500000"),
        ),
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(output_path)


if __name__ == "__main__":
    main()
