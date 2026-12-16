resource "aws_vpc" "lab" {
  cidr_block = "10.20.0.0/16"
  tags = {
    Name = local.name
  }
}

resource "aws_security_group" "lab" {
  name   = local.name
  vpc_id = aws_vpc.lab.id

  ingress {
    from_port   = 8443
    to_port     = 8443
    protocol    = "tcp"
    cidr_blocks = [aws_vpc.lab.cidr_block]
  }

  tags = {
    Name = local.name
  }
}

output "vpc_id" {
  value = aws_vpc.lab.id
}

output "security_group_id" {
  value = aws_security_group.lab.id
}
