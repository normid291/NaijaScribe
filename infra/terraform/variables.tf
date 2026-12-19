variable "aws_region" {
  description = "AWS region for the demo stack."
  type        = string
  default     = "eu-west-2"
}

variable "instance_type" {
  description = "EC2 instance type. t3.medium (4 GB) is the approved budget size; requires swap + 1 active video job."
  type        = string
  default     = "t3.medium"
}

variable "root_volume_size_gb" {
  description = "Root EBS volume size in GB."
  type        = number
  default     = 20
}

variable "data_volume_size_gb" {
  description = "Persistent EBS data volume size in GB (models/ and out/)."
  type        = number
  default     = 15
}

variable "github_repo" {
  description = "GitHub owner/name allowed to assume the OIDC deploy role."
  type        = string
  default     = "normid291/NaijaScribe"
}

variable "branch" {
  description = "Git branch that triggers deploys and is allowed to assume the deploy role."
  type        = string
  default     = "main"
}

variable "github_owner_id" {
  description = "Immutable GitHub owner account ID used in GitHub OIDC subject claims."
  type        = string
  default     = "137697359"
}

variable "github_repo_id" {
  description = "Immutable GitHub repository ID used in GitHub OIDC subject claims."
  type        = string
  default     = "1501911133"
}
