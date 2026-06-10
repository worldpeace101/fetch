# Infra — Terraform for AWS Lambda

## Prerequisites
- AWS CLI configured (`aws configure`)
- Terraform >= 1.6
- Python 3.12 with pip

## Deploy

1. **Build the Lambda package:**
   ```bash
   ./lambda_package.sh
   ```

2. **Initialize Terraform:**
   ```bash
   terraform init
   ```

3. **Create a `terraform.tfvars` file** (never commit this):
   ```hcl
   supabase_db_url     = "postgres://postgres:Idltcaa@123@db.xzabzumqgvksfbevrvzv.supabase.co:5432/postgres"
   supabase_jwt_secret = "your-supabase-jwt-secret"
   kiwi_api_key        = "your-kiwi-api-key"
   resend_api_key      = "your-resend-api-key"
   resend_from_email   = "alerts@yourdomain.com"
   ```

4. **Plan and apply:**
   ```bash
   terraform plan
   terraform apply
   ```

5. **Copy the output URL** into the frontend `.env`:
   ```
   VITE_CHECK_NOW_URL=https://xxxxx.lambda-url.us-east-1.on.aws/
   ```

## State
Terraform state is stored locally (`terraform.tfstate`). Keep it out of git.
