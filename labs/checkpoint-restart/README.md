# The Kinesis consumer crashed after the write

[AWS labs](../../README.md) · [Portfolio](https://github.com/wackymartinez07-cmd/cloud-sre-index) · `aws-03`

The stream contains **2, 3 and 5**. The consumer writes 3 to SQLite and dies before it saves the second checkpoint. The sink has two rows, but the cursor remembers only one. How do you restart without turning the correct total of **10** into 13?

![Kinesis replays the second record. SQLite suppresses one duplicate and finishes with three rows, sum 10 and checkpoint 3.](architecture/run.png)

## Run it

[Set up the two checkouts](../../README.md#run-locally), then run these commands from `cloud-sre-index`:

```sh
./lab prepare aws-03
./lab demo aws-03
./lab verify aws-03
```

Compare the checkpoint with the number of rows immediately after the crash. They should disagree. At the end, an empty stream read must leave the checkpoint at record 3.

## Why the replay is safe

The consumer restarts with `AFTER_SEQUENCE_NUMBER` at the first checkpoint. Kinesis returns the second record again. SQLite already has a row for that `(shard, sequence)` pair, so the consumer can advance the checkpoint without adding 3 twice.

The last record adds 5. Verification reads the shard from the beginning and compares the sequence numbers with the rows in SQLite. A matching sum on its own could hide a missing record and a duplicate.

[Input](fixtures/batch.json) · [Drill](src/drill.py) · [OpenTofu](infra/main.tf) · [Verification](tests/test_restart.py)

## What this tests locally

This uses one [Floci Kinesis shard](https://github.com/floci-io/floci/blob/2.6.0/docs/services/kinesis.md), one partition and a local SQLite sink. The consumer really stops and restarts. The drill does not test resharding, disk loss or exactly-once delivery by the stream.

<details>
<summary>Local architecture and diagram files</summary>

![A crash leaves the sink ahead of the cursor. Replay closes the gap.](architecture/local.svg)

[Diagram source](architecture/local.architecture.json) · [Interactive HTML](architecture/local.html) (open the downloaded file in a browser)

</details>

[Next: fail closed on incomplete change signals](../maintenance-gate/README.md)
