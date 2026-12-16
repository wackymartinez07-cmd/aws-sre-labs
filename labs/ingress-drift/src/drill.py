import json
from pathlib import Path
import sys

from botocore.exceptions import ClientError
from sandbox import WORK, aws, check, output, poll, repair

FIXTURE = json.loads((Path(__file__).resolve().parents[1] / 'fixtures/fault.json').read_text())
TRACE = WORK / 'ingress-observations.json'


def rules():
    group = aws('ec2').describe_security_groups(GroupIds=[output('security_group_id')])['SecurityGroups'][0]
    check(group['VpcId'] == output('vpc_id'), 'security group belongs to the wrong VPC')
    permissions = group['IpPermissions']
    check(all(not any(p.get(k) for k in ('Ipv6Ranges', 'PrefixListIds', 'UserIdGroupPairs'))
              for p in permissions), 'unexpected ingress source')
    return sorted((p['IpProtocol'], p.get('FromPort'), p.get('ToPort'), cidr['CidrIp'])
                  for p in permissions for cidr in p.get('IpRanges', []))


def expected(cidr):
    return (FIXTURE['protocol'], FIXTURE['port'], FIXTURE['port'], cidr)


def healthy():
    observed = rules()
    check(observed == [expected(FIXTURE['private_cidr'])], 'private ingress differs from foundation')
    TRACE.write_text(json.dumps({'healthy': observed}))
    print('healthy: private TCP 8443 ingress present')


def incident(observe=None):
    before = rules()
    private = expected(FIXTURE['private_cidr'])
    public = expected(FIXTURE['public_cidr'])
    check(before == [private], 'unexpected ingress before fault')
    aws('ec2').authorize_security_group_ingress(
        GroupId=output('security_group_id'),
        IpPermissions=[{'IpProtocol': FIXTURE['protocol'], 'FromPort': FIXTURE['port'],
                        'ToPort': FIXTURE['port'], 'IpRanges': [{'CidrIp': FIXTURE['public_cidr']}]}])
    drifted = poll(rules, lambda value: value == sorted([private, public]))
    if observe:
        observe('drifted')
    print('incident: public and private TCP 8443 rules observed')
    repair('aws_security_group.lab')
    restored = poll(rules, lambda value: value == [private])
    if observe:
        observe('restored')
    TRACE.write_text(json.dumps({'before': before, 'drifted': drifted, 'restored': restored}))
    print('recovery: public rule removed; private rule retained')


def cleanup():
    TRACE.unlink(missing_ok=True)
    client = aws('ec2')
    try:
        group = client.describe_security_groups(GroupIds=[output('security_group_id')])['SecurityGroups'][0]
    except ClientError as exc:
        if exc.response['Error']['Code'] == 'InvalidGroup.NotFound':
            return
        raise
    for permission in group['IpPermissions']:
        if (permission['IpProtocol'], permission.get('FromPort'), permission.get('ToPort')) == (
                FIXTURE['protocol'], FIXTURE['port'], FIXTURE['port']):
            if any(r['CidrIp'] == FIXTURE['public_cidr'] for r in permission.get('IpRanges', [])):
                client.revoke_security_group_ingress(
                    GroupId=output('security_group_id'),
                    IpPermissions=[{'IpProtocol': FIXTURE['protocol'], 'FromPort': FIXTURE['port'],
                                    'ToPort': FIXTURE['port'], 'IpRanges': [{'CidrIp': FIXTURE['public_cidr']}]}])


if __name__ == '__main__':
    phase, = sys.argv[1:]
    check(phase in ('healthy', 'incident'), 'unknown phase')
    {'healthy': healthy, 'incident': incident}[phase]()
