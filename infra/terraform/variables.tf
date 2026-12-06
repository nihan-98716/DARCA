variable "aws_region" {
  type        = string
  default     = "ap-southeast-2"
  description = "AWS region for DARCA deployment"
}

variable "project_name" {
  type    = string
  default = "darca"
}

variable "db_password" {
  type      = string
  sensitive = true
}

variable "veritrace_master_key" {
  type      = string
  sensitive = true
}

variable "darca_jwt_secret" {
  type      = string
  sensitive = true
}

variable "backend_image" {
  type        = string
  description = "ECR image URI for DARCA backend"
}

variable "frontend_image" {
  type        = string
  description = "ECR image URI for DARCA frontend"
}
