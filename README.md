# AWS incident labs

[Portfolio](https://github.com/wackymartinez07-cmd/cloud-sre-index) · [Choose a lab](#choose-a-lab) · [Run locally](#run-locally) · [Recorded checks](https://github.com/wackymartinez07-cmd/cloud-sre-index/blob/main/verification.json)

A Kinesis consumer writes a record and crashes before it saves the checkpoint. On restart it sees the same record again. **Should the total be 10 or 13?** Start with the [checkpoint drill](labs/checkpoint-restart/README.md) and follow the second write into SQLite.

![Kinesis replays the second record. SQLite suppresses one duplicate and finishes with three rows, sum 10 and checkpoint 3.](labs/checkpoint-restart/architecture/run.png)

## Choose a lab

| Lab | Incident | Evidence to look for |
|---|---|---|
| [`aws-01` · EC2](labs/ingress-drift/README.md) | Which rule made port 8443 public? | The repair keeps private access. |
| [`aws-02` · Secrets Manager](labs/secret-cutover/README.md) | The pending secret returns 403. Should you promote it? | The consumer still accepts the current version. |
| [`aws-03` · Kinesis](labs/checkpoint-restart/README.md) | How do you replay a write safely? | Three rows sum to 10 after one replay. |
| [`aws-04` · Step Functions](labs/maintenance-gate/README.md) | Can an approved change proceed without an alarm count? | Invalid input never enters `Proceed`. |
| [`aws-05` · CloudWatch Logs](labs/log-forensics/README.md) | Which API requests failed across both streams? | Two IDs appear once each, even with one result per page. |

## Run locally

Use an empty parent directory on Linux x86-64. You need access to both repositories, Python 3.11+, rootless Podman with user namespaces and cgroup v2, and public downloads during setup. No cloud account or cloud credentials are needed.

The emulator stores EC2 rules, labels, events and workflow history. These drills do not test network reachability or production IAM.

```sh
git clone https://github.com/wackymartinez07-cmd/cloud-sre-index.git
git clone https://github.com/wackymartinez07-cmd/aws-sre-labs.git
cd cloud-sre-index
./lab prepare aws-03
./lab demo aws-03
./lab verify aws-03
```

Already have both checkouts? Run only the `./lab` commands from `cloud-sre-index`. To try a different lab, use its ID in all three commands. Keep the two directories side by side.

- `prepare` downloads the pinned tools and builds the runner.
- `demo` walks through the incident in a disposable pod. The screenshot shows selected output from a local run.
- `verify` starts fresh, checks the service state independently and fails if cleanup leaves resources behind.

In the first run, compare the two rows in the sink with the checkpoint at record 1. The replay is intentional. In verification, the test compares the final sequence numbers with the shard instead of trusting the sum alone.

## Take it further

[AWS release guard](https://github.com/wackymartinez07-cmd/aws-release-guard) applies the same question to a deployment: the switch happened, but the controller never saved a final decision.
