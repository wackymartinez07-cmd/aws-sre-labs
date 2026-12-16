# Close public ingress without locking out the private network

[AWS labs](../../README.md) · [Portfolio](https://github.com/wackymartinez07-cmd/cloud-sre-index) · `aws-01`

Port 8443 is supposed to accept traffic from `10.20.0.0/16`. An out-of-band change adds `0.0.0.0/0` on the same port. Removing every 8443 rule would close the exposure and break the intended access. **Which rule can you safely remove?**

![EC2 reports both sources. The repair removes the public rule and keeps the private one.](architecture/run.png)

## Run it

[Set up the two checkouts](../../README.md#run-locally), then run these commands from `cloud-sre-index`:

```sh
./lab prepare aws-01
./lab demo aws-01
./lab verify aws-01
```

Look for `repair: plan exit 2`, followed by `steady state: plan exit 0`. The first is an expected change; the second means the configuration and the stored rules agree.

## Review the correction before applying it

The drill reads the security group through EC2 and checks that **both** sources are present. The saved OpenTofu plan must contain one in-place update to the group. Replacing the group or changing the VPC would fail the check.

After the apply, a separate EC2 read has to find the private rule and no public rule. A clean plan alone would not show a reviewer which source survived. Cleanup removes a leftover injected rule before destroying the group.

[Input](fixtures/fault.json) · [Drill](src/drill.py) · [OpenTofu](infra/main.tf) · [Verification](tests/test_drill.py)

## What this tests locally

The [Floci EC2 API](https://github.com/floci-io/floci/blob/2.6.0/docs/services/ec2.md) stores the group configuration. There is no instance behind the rule, so this exercise cannot tell you whether a packet reached an application.

<details>
<summary>Local architecture and diagram files</summary>

![The EC2 API introduces drift; OpenTofu corrects just the security group.](architecture/local.svg)

[Diagram source](architecture/local.architecture.json) · [Interactive HTML](architecture/local.html) (open the downloaded file in a browser)

</details>

[Next: reject a bad secret and roll back a promotion](../secret-cutover/README.md)
