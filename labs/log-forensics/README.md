# Find the two failed API requests in three errors

[AWS labs](../../README.md) · [Portfolio](https://github.com/wackymartinez07-cmd/cloud-sre-index) · `aws-05`

The logs contain a 503, a 502 and a 500. Only two belong to the API, and the first page returns just one match. Which requests failed, and how can you tell when the API starts serving healthy traffic again?

![The filter finds request-502 and request-503 across pages, then confirms traffic in a window without API errors.](architecture/run.png)

## Run it

[Set up the two checkouts](../../README.md#run-locally), then run these commands from `cloud-sre-index`:

```sh
./lab prepare aws-05
./lab demo aws-05
./lab verify aws-05
```

Look for `request-502` and `request-503` exactly once each. A worker emitted the 500. It must not appear in the API result.

## Two ways a log query can mislead you

**Stopping at page one.** The drill writes four events across `api-a` and `api-b`. It calls `FilterLogEvents` with `{ $.service = "api" && $.status >= 500 }` and a page size of one. It follows the returned tokens to exhaustion.

**Calling silence a recovery.** A later window contains no matching errors. An unfiltered read confirms that requests actually arrived. Verification repeats both queries and checks all four original events.

[Input](fixtures/events.json) · [Drill](src/drill.py) · [OpenTofu](infra/main.tf) · [Verification](tests/test_drill.py)

## What this tests locally

The [Floci CloudWatch Logs API](https://github.com/floci-io/floci/blob/2.6.0/docs/services/cloudwatch.md) runs in a private pod. The healthy requests are synthetic. This checks filtering and pagination, not a repair to a deployed API or production log ingestion latency. Cleanup deletes the two streams before the group.

<details>
<summary>Local architecture and diagram files</summary>

![A paginated query combines two log streams and excludes the worker error.](architecture/local.svg)

[Diagram source](architecture/local.architecture.json) · [Interactive HTML](architecture/local.html) (open the downloaded file in a browser)

</details>

[Continue with aws-release-guard](https://github.com/wackymartinez07-cmd/aws-release-guard)
