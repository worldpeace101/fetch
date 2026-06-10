# Flight Price Tracker

Personal flight price monitor. Checks prices 4×/day, records all-time lows per airline, and emails you whenever a confirmed new low is found.

**~$0/month** — Lambda free tier + Supabase free tier + Kiwi Tequila free tier + Resend free tier.

## Quickstart

### 1. Supabase
- Project is at https://xzabzumqgvksfbevrvzv.supabase.co
- Run migrations in `supabase/migrations/` in order (001 → 006) via the SQL editor

### 2. Kiwi Tequila API key
- Sign up at tequila.kiwi.com and get a free API key

### 3. Resend
- Sign up at resend.com, verify a sender domain/address, get an API key

### 4. Deploy the Lambda
```bash
cd infra
./lambda_package.sh
terraform init
# create terraform.tfvars (see infra/README.md)
terraform apply
```
Copy the `lambda_function_url` output.

### 5. Run the frontend
```bash
cd frontend
cp .env.example .env
# fill in VITE_SUPABASE_URL, VITE_SUPABASE_PUBLISHABLE_KEY, VITE_CHECK_NOW_URL
npm install
npm run dev
```

## Architecture
- **Frontend:** React SPA → Supabase (CRUD) + Lambda Function URL (check-now)
- **Backend:** Python Lambda triggered by EventBridge (4×/day) or Function URL
- **Alerts:** Email via Resend when a confirmed new all-time low is found
- **No always-on server**

See `../flight-tracker-design-doc.md` for full design details.
