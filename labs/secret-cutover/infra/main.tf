resource "aws_secretsmanager_secret" "lab" {
  name                    = local.name
  recovery_window_in_days = 0
  tags = {
    Name = local.name
  }
}

output "secret_arn" {
  value = aws_secretsmanager_secret.lab.arn
}
