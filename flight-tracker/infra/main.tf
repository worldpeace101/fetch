terraform {
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

provider "aws" {
  region = var.aws_region
}

# IAM role for Lambda
resource "aws_iam_role" "lambda_exec" {
  name = "flight-tracker-lambda-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "lambda_basic" {
  role       = aws_iam_role.lambda_exec.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

# CloudWatch log group
resource "aws_cloudwatch_log_group" "lambda_logs" {
  name              = "/aws/lambda/flight-tracker"
  retention_in_days = 14
}

# Deployment package (built by lambda_package.sh)
data "archive_file" "lambda_zip" {
  type        = "zip"
  source_dir  = "${path.module}/../lambda/package"
  output_path = "${path.module}/lambda.zip"
}

# Lambda function
resource "aws_lambda_function" "flight_tracker" {
  function_name    = "flight-tracker"
  role             = aws_iam_role.lambda_exec.arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256
  timeout          = 300
  memory_size      = 256

  depends_on = [aws_cloudwatch_log_group.lambda_logs]

  environment {
    variables = {
      SUPABASE_DB_URL       = var.supabase_db_url
      SUPABASE_JWT_SECRET   = var.supabase_jwt_secret
      FLIGHT_PROVIDER       = var.flight_provider
      KIWI_API_KEY          = var.kiwi_api_key
      DUFFEL_ACCESS_TOKEN   = var.duffel_access_token
      AMADEUS_CLIENT_ID     = var.amadeus_client_id
      AMADEUS_CLIENT_SECRET = var.amadeus_client_secret
      AMADEUS_BASE_URL      = var.amadeus_base_url
      RESEND_API_KEY        = var.resend_api_key
      RESEND_FROM_EMAIL     = var.resend_from_email
    }
  }
}

# Function URL (auth enforced inside the Lambda via JWT)
resource "aws_lambda_function_url" "check_now" {
  function_name      = aws_lambda_function.flight_tracker.function_name
  authorization_type = "NONE"

  cors {
    allow_origins = ["*"]
    allow_methods = ["POST"]
    allow_headers = ["content-type", "authorization"]
    max_age       = 86400
  }
}

# EventBridge Scheduler IAM role
resource "aws_iam_role" "scheduler_exec" {
  name = "flight-tracker-scheduler-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "scheduler.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "scheduler_invoke" {
  role = aws_iam_role.scheduler_exec.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "lambda:InvokeFunction"
      Resource = aws_lambda_function.flight_tracker.arn
    }]
  })
}

# EventBridge Scheduler — fires 4x/day (00:00, 06:00, 12:00, 18:00 UTC)
resource "aws_scheduler_schedule" "four_times_daily" {
  name       = "flight-tracker-4x-daily"
  group_name = "default"

  flexible_time_window { mode = "OFF" }

  schedule_expression = "cron(0 */6 * * ? *)"

  target {
    arn      = aws_lambda_function.flight_tracker.arn
    role_arn = aws_iam_role.scheduler_exec.arn
    input    = "{}"
  }
}
