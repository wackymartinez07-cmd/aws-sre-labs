resource "aws_iam_role" "lab" {
  name = local.name
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "states.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
  tags = {
    Name = local.name
  }
}

resource "aws_sfn_state_machine" "lab" {
  name     = local.name
  role_arn = aws_iam_role.lab.arn
  type     = "STANDARD"
  definition = jsonencode({
    StartAt = "CheckAlarm"
    States = {
      CheckAlarm = {
        Type = "Choice"
        Choices = [
          { Not = { Variable = "$.active_alarms", IsPresent = true }, Next = "InvalidSignal" },
          { Not = { Variable = "$.active_alarms", IsNumeric = true }, Next = "InvalidSignal" },
          { Variable = "$.active_alarms", NumericLessThan = 0, Next = "InvalidSignal" }
        ]
        Default = "CheckWholeCount"
      }
      CheckWholeCount = {
        Type          = "Choice"
        QueryLanguage = "JSONata"
        Choices = [{
          Condition = "{% $states.input.active_alarms != $floor($states.input.active_alarms) %}"
          Next      = "InvalidSignal"
        }]
        Default = "CheckAlarmCount"
      }
      CheckAlarmCount = {
        Type = "Choice"
        Choices = [
          { Variable = "$.active_alarms", NumericGreaterThan = 0, Next = "ChangeBlocked" }
        ]
        Default = "CheckApproval"
      }
      CheckApproval = {
        Type = "Choice"
        Choices = [{
          And = [
            { Variable = "$.approved", IsPresent = true },
            { Variable = "$.approved", IsBoolean = true },
            { Variable = "$.approved", BooleanEquals = true }
          ]
          Next = "Proceed"
        }]
        Default = "ChangeBlocked"
      }
      Proceed       = { Type = "Pass", Result = "PROCEED", End = true }
      ChangeBlocked = { Type = "Fail", Error = "ChangeBlocked" }
      InvalidSignal = { Type = "Fail", Error = "InvalidSignal" }
    }
  })
  tags = {
    Name = local.name
  }
}

output "state_machine_arn" {
  value = aws_sfn_state_machine.lab.arn
}
