# Liquidity Mining Rewards

Liquidity mining rewards project built with Solidity, Python, and DevOps tooling. This repo combines a simplified on-chain liquidity mining distributor contract with a Python planning API that helps users and operators estimate campaign rewards, compare campaigns, and model reward budgets before deploying capital.

## Why This Project Is Useful

- estimate net liquidity mining rewards from a USD deposit size and campaign duration
- compare multiple reward campaigns using the same principal and compounding schedule
- model reward budgets from token emissions and expected TVL
- review a Solidity liquidity mining contract with multi-campaign support
- run the planning API with Docker, Compose, Prometheus, Grafana, Kubernetes, and GitHub Actions

## What Is Included

- `LiquidityMiningRewards.sol`: simplified multi-campaign liquidity mining distributor
- `MockERC20.sol`: mock LP and reward tokens for local Solidity tests
- Python FastAPI service for campaign previews, comparisons, and budget planning
- sample reward plan generator that writes a JSON report
- GitHub Actions CI, Docker, Prometheus, Grafana, and Kubernetes examples

## Contract Features

- owner can create campaigns for LP tokens with start time, end time, and reward rate
- owner funds rewards in a separate reward token
- users deposit LP tokens, claim rewards, withdraw liquidity, or exit fully
- reward accrual stops automatically at campaign end
- owner can update reward rate for an active campaign

## API Endpoints

- `GET /health`
- `GET /state`
- `GET /campaigns`
- `GET /campaign/{campaign_id}`
- `GET /preview/{campaign_id}?principal_usd=5000&days=90&compound_frequency=weekly`
- `GET /compare?campaign_ids=base-eth-usdc,arbitrum-stable-usdc&principal_usd=5000&days=120&compound_frequency=weekly`
- `GET /budget/{campaign_id}?reward_budget_tokens=75000&days=90&expected_tvl_usd=1500000`
- `GET /metrics`

## Campaign Configuration

The Python service reads `config/campaigns.json`.

```json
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
      "minimum_principal_usd": "250"
    }
  ]
}
```

## Environment Variables

Create a local `.env` file from `.env.example`:

```env
SERVICE_NAME=liquidity-mining-rewards
APP_HOST=0.0.0.0
APP_PORT=8000
LOG_LEVEL=INFO
CAMPAIGN_CONFIG_PATH=config/campaigns.json
HOST_PORT=18027
PROMETHEUS_PORT=19097
GRAFANA_PORT=13007
```

What each value means:

- `SERVICE_NAME`: label returned by the API
- `APP_HOST`: bind address for FastAPI
- `APP_PORT`: application port
- `LOG_LEVEL`: application log level
- `CAMPAIGN_CONFIG_PATH`: path to the campaign catalog JSON file
- `HOST_PORT`: local Docker Compose API port
- `PROMETHEUS_PORT`: local Prometheus port
- `GRAFANA_PORT`: local Grafana port

## Run Locally

### macOS / Linux

```bash
cp .env.example .env
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.main
```

### Windows (PowerShell)

```powershell
Copy-Item .env.example .env
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements-dev.txt
py -m app.main
```

The API is available at `http://127.0.0.1:8000`.

## Example Requests

### Check service health

```bash
curl http://127.0.0.1:8000/health
```

### Preview one campaign

```bash
curl "http://127.0.0.1:8000/preview/base-eth-usdc?principal_usd=5000&days=90&compound_frequency=weekly"
```

### Compare campaigns

```bash
curl "http://127.0.0.1:8000/compare?campaign_ids=base-eth-usdc,arbitrum-stable-usdc,polygon-gov-usdc&principal_usd=5000&days=120&compound_frequency=weekly"
```

### Plan a reward budget

```bash
curl "http://127.0.0.1:8000/budget/base-eth-usdc?reward_budget_tokens=75000&days=90&expected_tvl_usd=1500000"
```

## Generate Sample Reward Plans

```bash
python -m scripts.generate_reward_plans --output data/sample-reward-plans.json
```

That command writes preview, comparison, and budget samples using the public config in `config/campaigns.json`.

## Run Common Commands

```bash
make install
make format
make lint
make test-python
make test-solidity
make samples
make ci-local
make docker-up
make docker-down
```

## Run with Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

Services:

- API: `http://127.0.0.1:18027`
- Prometheus: `http://127.0.0.1:19097`
- Grafana: `http://127.0.0.1:13007` with default login `admin` / `admin`

## Monitoring

Prometheus scrapes `/metrics` and Grafana auto-loads a dashboard with:

- preview and comparison requests by campaign
- reward budget planning requests
- configured campaign count
- request latency

## Kubernetes

An example manifest is included at `deploy/kubernetes/liquidity-mining-rewards.yaml`. It includes:

- ConfigMap for the campaign catalog
- Deployment
- Service
- readiness and liveness probes

## Project Structure

```text
app/
  config.py
  logger.py
  main.py
  metrics.py
  models.py
  service.py
config/
  campaigns.json
scripts/
  generate_reward_plans.py
src/
  LiquidityMiningRewards.sol
  MockERC20.sol
test/
  LiquidityMiningRewards.t.sol
tests/
  test_api.py
deploy/
  kubernetes/liquidity-mining-rewards.yaml
```

## Important Notes

- This project is for planning and education. Real LP price movements, impermanent loss, emissions, and TVL can change quickly.
- The Solidity contract is a simplified reference implementation. It is useful for local testing, demos, and learning, but production deployments need deeper review and hardening.

## License

MIT. See [LICENSE](./LICENSE).
