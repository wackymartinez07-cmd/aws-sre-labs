# Should an approved change run without an alarm count?

[AWS labs](../../README.md) · [Portfolio](https://github.com/wackymartinez07-cmd/cloud-sre-index) · `aws-04`

An operator approves maintenance. The next request omits `active_alarms`. Treating a missing count as zero would send the change down the same path as a healthy service. This Step Functions gate keeps those cases separate.

![Approved maintenance proceeds at zero alarms. An active alarm blocks the change, and missing or malformed counts produce InvalidSignal.](architecture/run.png)

## Run it

[Set up the two checkouts](../../README.md#run-locally), then run these commands from `cloud-sre-index`:

```sh
./lab prepare aws-04
./lab demo aws-04
./lab verify aws-04
```

Compare `ChangeBlocked` with `InvalidSignal`. One says the gate has a reason to stop the change. The other says the input cannot support the decision.

## Read the history, not just the final status

The Choice states check that the count is present and numeric. A JSONata check rejects fractions. A missing, null, boolean, string, negative or fractional count returns `InvalidSignal`. A positive count or an approval other than boolean `true` blocks the change.

The drill follows every page of execution history. No rejected execution may enter `Proceed`, even briefly. A fresh execution with explicit approval and zero alarms must return `PROCEED`.

[Input](fixtures/cases.json) · [Drill](src/drill.py) · [OpenTofu](infra/main.tf) · [Verification](tests/test_drill.py)

## What this tests locally

OpenTofu creates a [Floci Standard workflow](https://github.com/floci-io/floci/blob/2.6.0/docs/services/step-functions.md) and its service role. The [Choice implementation](https://github.com/floci-io/floci/blob/2.6.0/src/main/java/io/floci/aws/services/stepfunctions/ChoiceOperators.java) evaluates synthetic inputs; no maintenance or Lambda function runs. The emulator retains completed histories until the pod stops. The gate cannot verify alarm freshness or the approver’s identity.

<details>
<summary>Local architecture and diagram files</summary>

![Choice states distinguish missing or invalid signals from valid but blocked changes.](architecture/local.svg)

[Diagram source](architecture/local.architecture.json) · [Interactive HTML](architecture/local.html) (open the downloaded file in a browser)

</details>

[Next: find failed requests across paginated log streams](../log-forensics/README.md)
