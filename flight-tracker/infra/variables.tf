variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "supabase_db_url" {
  type      = string
  sensitive = true
}

variable "supabase_jwt_secret" {
  type      = string
  sensitive = true
}

variable "flight_provider" {
  type    = string
  default = "kiwi"
}

variable "kiwi_api_key" {
  type      = string
  default   = ""
  sensitive = true
}

variable "duffel_access_token" {
  type      = string
  default   = ""
  sensitive = true
}

variable "amadeus_client_id" {
  type    = string
  default = ""
}

variable "amadeus_client_secret" {
  type      = string
  default   = ""
  sensitive = true
}

variable "amadeus_base_url" {
  type    = string
  default = "https://test.api.amadeus.com"
}

variable "resend_api_key" {
  type      = string
  sensitive = true
}

variable "resend_from_email" {
  type = string
}
