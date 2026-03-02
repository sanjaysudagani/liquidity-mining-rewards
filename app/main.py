from __future__ import annotations

from decimal import Decimal

from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
import uvicorn

from app.config import load_service_config, load_settings
from app.logger import configure_logging
from app.metrics import CONFIGURED_CAMPAIGNS
from app.service import LiquidityMiningError, LiquidityMiningService


def create_app() -> FastAPI:
    settings = load_settings()
    configure_logging(settings.log_level)
    service = LiquidityMiningService(
        settings=settings,
        service_config=load_service_config(settings),
    )
    CONFIGURED_CAMPAIGNS.set(len(service.service_config.campaigns_by_id))

    app = FastAPI(title=settings.service_name, version="1.0.0")

    @app.exception_handler(LiquidityMiningError)
    async def handle_liquidity_error(_, exc: LiquidityMiningError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.get("/health")
    async def health() -> dict:
        return service.health()

    @app.get("/state")
    async def state() -> dict:
        return service.describe_state()

    @app.get("/campaigns")
    async def campaigns() -> dict:
        return {"campaigns": service.list_campaigns()}

    @app.get("/campaign/{campaign_id}")
    async def campaign(campaign_id: str) -> dict:
        return service.get_campaign(campaign_id)

    @app.get("/preview/{campaign_id}")
    async def preview(
        campaign_id: str,
        principal_usd: Decimal = Query(..., gt=0),
        days: int = Query(..., gt=0),
        compound_frequency: str = Query("weekly"),
    ) -> dict:
        return service.preview(
            campaign_id=campaign_id,
            principal_usd=principal_usd,
            days=days,
            compound_frequency=compound_frequency,
        )

    @app.get("/compare")
    async def compare(
        campaign_ids: str,
        principal_usd: Decimal = Query(..., gt=0),
        days: int = Query(..., gt=0),
        compound_frequency: str = Query("weekly"),
    ) -> dict:
        return service.compare(
            campaign_ids=campaign_ids,
            principal_usd=principal_usd,
            days=days,
            compound_frequency=compound_frequency,
        )

    @app.get("/budget/{campaign_id}")
    async def budget(
        campaign_id: str,
        reward_budget_tokens: Decimal = Query(..., gt=0),
        days: int = Query(..., gt=0),
        expected_tvl_usd: Decimal = Query(..., gt=0),
    ) -> dict:
        return service.plan_budget(
            campaign_id=campaign_id,
            reward_budget_tokens=reward_budget_tokens,
            days=days,
            expected_tvl_usd=expected_tvl_usd,
        )

    @app.get("/metrics")
    async def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app


def main() -> None:
    settings = load_settings()
    uvicorn.run(
        "app.main:create_app",
        factory=True,
        host=settings.app_host,
        port=settings.app_port,
        reload=False,
    )


if __name__ == "__main__":
    main()
