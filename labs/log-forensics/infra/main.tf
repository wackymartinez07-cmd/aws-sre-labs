resource "aws_cloudwatch_log_group" "lab" {
  name              = local.name
  retention_in_days = 1
  tags = {
    Name = local.name
  }
}

output "log_group" {
  value = aws_cloudwatch_log_group.lab.name
}
