# Lambda — Flight Price Checker

Single Python function that handles both triggers:
- **Scheduled (EventBridge):** processes all active routes 4×/day
- **Function URL (HTTP POST):** checks one route on demand (called by the frontend after adding a route)

## Local dev

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest tests/ -v
```

## Environment variables

| Variable | Required | Notes |
|---|---|---|
| SUPABASE_DB_URL | yes | postgres://... direct connection |
| SUPABASE_JWT_SECRET | yes | from Supabase project settings |
| FLIGHT_PROVIDER | yes | kiwi \| duffel \| amadeus |
| KIWI_API_KEY | if provider=kiwi | Tequila API key |
| DUFFEL_ACCESS_TOKEN | if provider=duffel | |
| AMADEUS_CLIENT_ID | if provider=amadeus | |
| AMADEUS_CLIENT_SECRET | if provider=amadeus | |
| AMADEUS_BASE_URL | if provider=amadeus | defaults to test API |
| RESEND_API_KEY | yes | |
| RESEND_FROM_EMAIL | yes | verified sender address |

## Deployment

See `../infra/README.md` for Terraform deployment.
