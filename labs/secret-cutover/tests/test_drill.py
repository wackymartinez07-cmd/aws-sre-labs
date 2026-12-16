import hmac
import json
import os

from sandbox import WORK, aws, check, output
from src import drill


def test_consumer_probes_and_version_stages():
    phase = os.environ['LAB_PHASE']
    assert phase in ('healthy', 'incident')
    client = aws('secretsmanager')
    arn = output('secret_arn')
    if phase == 'healthy':
        drill.healthy()
    else:
        before = client.get_secret_value(SecretId=arn, VersionStage='AWSCURRENT')
        check(hmac.compare_digest(before['SecretString'], drill.VALUES['v1']), 'wrong initial version')
        stages = []

        def observe(stage):
            current = client.get_secret_value(SecretId=arn, VersionStage='AWSCURRENT')
            pending = client.get_secret_value(SecretId=arn, VersionStage='AWSPENDING')
            expected = drill.VALUES['v2'] if stage == 'promoted' else drill.VALUES['v1']
            check(hmac.compare_digest(current['SecretString'], expected), 'wrong current value during cutover')
            check(hmac.compare_digest(pending['SecretString'], drill.VALUES['v2']), 'wrong candidate value')
            current_status = drill.probe(current['SecretString'])
            pending_status = drill.probe(pending['SecretString'])
            assert current_status == 200
            assert pending_status == (403 if stage == 'rejected' else 200)
            assert (current['VersionId'] == before['VersionId']) == (stage != 'promoted')
            stages.append(stage)

        drill.incident(observe)
        assert stages == ['rejected', 'ready', 'promoted', 'rolled_back']

    trace = json.loads((WORK / 'secret-observations.json').read_text())
    current = client.get_secret_value(SecretId=output('secret_arn'), VersionStage='AWSCURRENT')
    assert current['VersionId'] == trace['v1']
    check(hmac.compare_digest(current['SecretString'], drill.VALUES['v1']), 'wrong current version')
    if phase == 'healthy':
        assert trace['healthy_probe'] == 'accepted'
        with drill.consumer([drill.VALUES['v1']]):
            status = drill.probe(current['SecretString'])
            assert status == 200
    else:
        pending = client.get_secret_value(SecretId=output('secret_arn'), VersionStage='AWSPENDING')
        assert pending['VersionId'] == trace['v2'] != trace['v1']
        check(hmac.compare_digest(pending['SecretString'], drill.VALUES['v2']), 'wrong pending version')
        assert trace['failed_probe'] == 403
        assert trace['after_failure'] == trace['v1']
        assert trace['good_probe'] == 200 and trace['promoted'] == trace['v2']
        assert trace['rollback'] == trace['v1'] and trace['rollback_probe'] == 200
        with drill.consumer([drill.VALUES['v1'], drill.VALUES['v2']]):
            current_status = drill.probe(current['SecretString'])
            pending_status = drill.probe(pending['SecretString'])
            assert current_status == 200
            assert pending_status == 200
