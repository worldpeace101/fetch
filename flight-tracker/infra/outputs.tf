output "lambda_function_url" {
  description = "Paste this into the frontend VITE_CHECK_NOW_URL env var"
  value       = aws_lambda_function_url.check_now.function_url
}
