resource "aws_kinesis_stream" "lab" {
  name        = local.name
  shard_count = 1
}

output "stream" {
  value = aws_kinesis_stream.lab.name
}
