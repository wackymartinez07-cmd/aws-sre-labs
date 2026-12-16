# Rotate a secret the consumer is not ready for

[AWS labs](../../README.md) · [Portfolio](https://github.com/wackymartinez07-cmd/cloud-sre-index) · `aws-02`

Secrets Manager accepts a new version. The service that needs it returns **HTTP 403**. If you move `AWSCURRENT` now, the next consumer will fetch a value it cannot use. Can you test the candidate without interrupting the working version?

![The candidate fails its first probe. The working version stays current, then returns after a successful promotion and rollback.](architecture/run.png)

## Run it

[Set up the two checkouts](../../README.md#run-locally), then run these commands from `cloud-sre-index`:

```sh
./lab prepare aws-02
./lab demo aws-02
./lab verify aws-02
```

Compare the version IDs, not secret values. The original ID must stay current after the rejection and return after rollback. The screenshot abbreviates the IDs.

## A successful write is not a successful cutover

The drill stages v2 as `AWSPENDING` and probes a local HTTP consumer that only accepts v1. After the 403, it reads `AWSCURRENT` again and probes that version. Both the ID and the response matter.

Once the consumer accepts v2, the drill retries the probe, moves the current label from the version it just observed and tests the promoted value. It then moves the label back and checks that v1 still works. The test reads the labels independently.

[Input](fixtures/cutover.json) · [Drill](src/drill.py) · [OpenTofu](infra/main.tf) · [Verification](tests/test_drill.py)

## What this tests locally

OpenTofu manages only the [Floci Secrets Manager](https://github.com/floci-io/floci/blob/2.6.0/docs/services/secrets-manager.md) metadata. The synthetic versions belong to the drill. Cleanup removes temporary labels and deletes the owned secret with a zero-day recovery window. The probe does not exercise a real issuer, IAM policy or scheduled rotation.

<details>
<summary>Local architecture and diagram files</summary>

![The consumer probes the pending value before the current label changes.](architecture/local.svg)

[Diagram source](architecture/local.architecture.json) · [Interactive HTML](architecture/local.html) (open the downloaded file in a browser)

</details>

[Next: replay a stream after a checkpoint crash](../checkpoint-restart/README.md)
