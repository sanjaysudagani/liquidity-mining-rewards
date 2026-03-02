from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.main import create_app


@pytest.fixture()
def test_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    config_path = tmp_path / "campaigns.json"
    config_path.write_text(
        json.dumps(
            {
                "campaigns": [
                    {
                        "campaign_id": "base-eth-usdc",
                        "protocol": "Open Pool",
                        "chain": "Base",
                        "lp_token_symbol": "ETH-USDC LP",
                        "reward_token_symbol": "OPN",
                        "lp_token_price_usd": "24.50",
                        "reward_token_price_usd": "1.80",
                        "base_apr": "22.00",
                        "platform_fee_bps": 200,
                        "estimated_il_bps": 150,
                        "lock_days": 14,
                        "minimum_principal_usd": "250",
                        "notes": "Base campaign",
                    },
                    {
                        "campaign_id": "arbitrum-stable-usdc",
                        "protocol": "Stable Range",
                        "chain": "Arbitrum",
                        "lp_token_symbol": "USDC-USDT LP",
                        "reward_token_symbol": "SRG",
                        "lp_token_price_usd": "12.00",
                        "reward_token_price_usd": "0.90",
                        "base_apr": "14.50",
                        "platform_fee_bps": 150,
                        "estimated_il_bps": 25,
                        "lock_days": 7,
                        "minimum_principal_usd": "100",
                        "notes": "Stable campaign",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("CAMPAIGN_CONFIG_PATH", str(config_path))
    return TestClient(create_app())


def test_health_endpoint(test_client: TestClient) -> None:
    response = test_client.get("/health")
    assert response.status_code == 200
    assert response.json()["configured_campaigns"] == 2


def test_campaigns_endpoint_returns_configured_campaigns(
    test_client: TestClient,
) -> None:
    response = test_client.get("/campaigns")
    assert response.status_code == 200
    assert response.json()["campaigns"][0]["campaign_id"] == "base-eth-usdc"


def test_preview_endpoint_returns_projection(test_client: TestClient) -> None:
    response = test_client.get(
        "/preview/base-eth-usdc",
        params={
            "principal_usd": "5000",
            "days": "90",
            "compound_frequency": "weekly",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["campaign"]["campaign_id"] == "base-eth-usdc"
    assert payload["ending_position_usd"] > 5000


def test_compare_endpoint_returns_ranking(test_client: TestClient) -> None:
    response = test_client.get(
        "/compare",
        params={
            "campaign_ids": "base-eth-usdc,arbitrum-stable-usdc",
            "principal_usd": "5000",
            "days": "120",
            "compound_frequency": "weekly",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert len(payload["ranked_results"]) == 2
    assert payload["best_campaign_id"] in {"base-eth-usdc", "arbitrum-stable-usdc"}


def test_budget_endpoint_returns_emission_plan(test_client: TestClient) -> None:
    response = test_client.get(
        "/budget/base-eth-usdc",
        params={
            "reward_budget_tokens": "75000",
            "days": "90",
            "expected_tvl_usd": "1500000",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["annualized_apr_percent"] > 0
    assert payload["daily_reward_tokens"] > 0


def test_invalid_compounding_frequency_returns_400(test_client: TestClient) -> None:
    response = test_client.get(
        "/preview/base-eth-usdc",
        params={
            "principal_usd": "5000",
            "days": "90",
            "compound_frequency": "hourly",
        },
    )
    assert response.status_code == 400
    assert "compound_frequency" in response.json()["detail"]


def test_metrics_endpoint_returns_prometheus_output(test_client: TestClient) -> None:
    response = test_client.get("/metrics")
    assert response.status_code == 200
    assert "liquidity_mining_rewards_requests_total" in response.text


def test_state_endpoint_includes_recent_requests(test_client: TestClient) -> None:
    test_client.get(
        "/preview/base-eth-usdc",
        params={
            "principal_usd": "5000",
            "days": "90",
            "compound_frequency": "weekly",
        },
    )
    response = test_client.get("/state")
    assert response.status_code == 200
    assert response.json()["recent_requests"]
