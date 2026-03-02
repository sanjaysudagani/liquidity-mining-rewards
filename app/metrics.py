from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

REQUESTS_TOTAL = Counter(
    "liquidity_mining_rewards_requests_total",
    "Total liquidity mining planning requests handled by the service",
    labelnames=("campaign_id", "operation", "outcome"),
)

REQUEST_LATENCY_MS = Histogram(
    "liquidity_mining_rewards_request_latency_ms",
    "Latency for liquidity mining planning operations",
    labelnames=("operation",),
    buckets=(1, 5, 10, 25, 50, 100, 250, 500, 1000),
)

CONFIGURED_CAMPAIGNS = Gauge(
    "liquidity_mining_rewards_configured_campaigns",
    "Number of configured liquidity mining campaigns",
)
