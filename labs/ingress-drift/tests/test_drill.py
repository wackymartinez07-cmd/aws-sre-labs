import json
import os

from sandbox import WORK, aws, output
from src import drill


def test_ingress_drift_and_repair():
    phase = os.environ['LAB_PHASE']
    assert phase in ('healthy', 'incident')
    client = aws('ec2')

    def sources():
        observed = client.describe_security_groups(GroupIds=[output('security_group_id')])['SecurityGroups'][0]
        return sorted((p['IpProtocol'], p.get('FromPort'), p.get('ToPort'), r['CidrIp'])
                      for p in observed['IpPermissions'] for r in p.get('IpRanges', []))

    private_rule = ('tcp', 8443, 8443, '10.20.0.0/16')
    public_rule = ('tcp', 8443, 8443, '0.0.0.0/0')
    if phase == 'healthy':
        drill.healthy()
    else:
        assert sources() == [private_rule]
        stages = []

        def observe(stage):
            expected = sorted([private_rule, public_rule]) if stage == 'drifted' else [private_rule]
            assert sources() == expected
            stages.append(stage)

        drill.incident(observe)
        assert stages == ['drifted', 'restored']

    group = client.describe_security_groups(GroupIds=[output('security_group_id')])['SecurityGroups'][0]
    assert group['VpcId'] == output('vpc_id')
    sources = [(p['IpProtocol'], p.get('FromPort'), p.get('ToPort'), r['CidrIp'])
               for p in group['IpPermissions'] for r in p.get('IpRanges', [])]
    assert sources == [('tcp', 8443, 8443, '10.20.0.0/16')]
    assert all(not any(p.get(k) for k in ('Ipv6Ranges', 'PrefixListIds', 'UserIdGroupPairs'))
               for p in group['IpPermissions'])
    trace = json.loads((WORK / 'ingress-observations.json').read_text())
    private = ['tcp', 8443, 8443, '10.20.0.0/16']
    public = ['tcp', 8443, 8443, '0.0.0.0/0']
    if phase == 'healthy':
        assert trace['healthy'] == [private]
    else:
        assert trace['before'] == [private]
        assert sorted(trace['drifted']) == sorted([private, public])
        assert trace['restored'] == [private]
