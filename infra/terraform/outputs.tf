output "instance_id" {
  description = "EC2 instance ID (used for SSM and GitHub variable EC2_INSTANCE_ID)."
  value       = aws_instance.app.id
}

output "public_ip" {
  description = "Elastic IP address."
  value       = aws_eip.app.public_ip
}

output "ec2_hostname" {
  description = "Candidate EC2 public DNS hostname (tested/fallback handled on the instance)."
  value       = "ec2-${replace(aws_eip.app.public_ip, ".", "-")}.${var.aws_region}.compute.amazonaws.com"
}

output "sslip_hostname" {
  description = "Fallback sslip.io hostname."
  value       = "${replace(aws_eip.app.public_ip, ".", "-")}.sslip.io"
}

output "github_deploy_role_arn" {
  description = "OIDC role ARN for GitHub Actions (set as repo variable AWS_ROLE_ARN)."
  value       = aws_iam_role.github_deploy.arn
}

output "aws_region" {
  description = "Region for the stack."
  value       = var.aws_region
}

output "ssm_parameter_name" {
  description = "SecureString parameter the operator creates manually with the app .env contents."
  value       = "/naijascribe/prod/app-env"
}

output "ssm_shell_command" {
  description = "Shell access without port 22 (requires AWS Session Manager plugin locally)."
  value       = "aws ssm start-session --target ${aws_instance.app.id} --region ${var.aws_region}"
}
