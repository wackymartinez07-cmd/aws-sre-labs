from contextlib import contextmanager
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from threading import Thread

from sandbox import WORK, aws, check, output, request

VALUES = json.loads((Path(__file__).resolve().parents[1] / 'fixtures/cutover.json').read_text())
TRACE = WORK / 'secret-observations.json'


@contextmanager
def consumer(accepted):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            token = json.loads(self.rfile.read(int(self.headers['Content-Length'])))['token']
            valid = self.path == '/probe' and any(hmac.compare_digest(token, item) for item in self.server.accepted)
            self.send_response(200 if valid else 403)
            self.send_header('Content-Length', '0')
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 8103), Handler)
    server.accepted = set(accepted)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def probe(value):
    return request('POST', 'http://127.0.0.1:8103/probe', {'token': value})[0]


def current(client):
    return client.get_secret_value(SecretId=output('secret_arn'), VersionStage='AWSCURRENT')


def healthy():
    client = aws('secretsmanager')
    created = client.put_secret_value(SecretId=output('secret_arn'), SecretString=VALUES['v1'])
    observed = current(client)
    check(observed['VersionId'] == created['VersionId'], 'initial version is not current')
    with consumer([VALUES['v1']]):
        check(probe(observed['SecretString']) == 200, 'initial consumer probe failed')
    TRACE.write_text(json.dumps({'v1': observed['VersionId'], 'healthy_probe': 'accepted'}))
    print(f"healthy: version {observed['VersionId']} accepted")


def incident(observe=None):
    client = aws('secretsmanager')
    arn = output('secret_arn')
    original = current(client)
    check(hmac.compare_digest(original['SecretString'], VALUES['v1']), 'initial version is not v1')
    staged = client.put_secret_value(SecretId=arn, SecretString=VALUES['v2'], VersionStages=['AWSPENDING'])
    pending = client.get_secret_value(SecretId=arn, VersionStage='AWSPENDING')
    check(pending['VersionId'] == staged['VersionId'] != original['VersionId'], 'candidate was not staged')
    with consumer([VALUES['v1']]) as service:
        check(probe(pending['SecretString']) == 403, 'unprepared consumer accepted candidate')
        after_failed_probe = current(client)
        check(after_failed_probe['VersionId'] == original['VersionId'], 'failed probe changed current version')
        check(probe(after_failed_probe['SecretString']) == 200, 'old version stopped working')
        if observe:
            observe('rejected')
        print(f"incident: candidate {pending['VersionId']} rejected; current {original['VersionId']} unchanged")
        service.accepted.add(VALUES['v2'])
        check(probe(pending['SecretString']) == 200, 'prepared consumer rejected candidate')
        if observe:
            observe('ready')
        client.update_secret_version_stage(SecretId=arn, VersionStage='AWSCURRENT',
                                           MoveToVersionId=pending['VersionId'],
                                           RemoveFromVersionId=after_failed_probe['VersionId'])
        promoted = current(client)
        check(promoted['VersionId'] == pending['VersionId'] and probe(promoted['SecretString']) == 200,
              'promoted candidate is not usable')
        if observe:
            observe('promoted')
        client.update_secret_version_stage(SecretId=arn, VersionStage='AWSCURRENT',
                                           MoveToVersionId=original['VersionId'],
                                           RemoveFromVersionId=promoted['VersionId'])
        restored = current(client)
        check(restored['VersionId'] == original['VersionId'] and probe(restored['SecretString']) == 200,
              'rollback did not restore the old version')
        if observe:
            observe('rolled_back')
    TRACE.write_text(json.dumps({'v1': original['VersionId'], 'v2': pending['VersionId'],
                                 'failed_probe': 403, 'after_failure': after_failed_probe['VersionId'],
                                 'good_probe': 200, 'promoted': promoted['VersionId'],
                                 'rollback': restored['VersionId'], 'rollback_probe': 200}))
    print(f"recovery: promoted {promoted['VersionId']}, then restored {restored['VersionId']}")


def cleanup():
    client = aws('secretsmanager')
    arn = output('secret_arn')
    args = {'SecretId': arn, 'IncludeDeprecated': True}
    while True:
        page = client.list_secret_version_ids(**args)
        for version in page['Versions']:
            for stage in version.get('VersionStages', []):
                if stage in ('AWSPENDING', 'AWSPREVIOUS'):
                    client.update_secret_version_stage(SecretId=arn, VersionStage=stage,
                                                       RemoveFromVersionId=version['VersionId'])
        if not page.get('NextToken'):
            break
        args['NextToken'] = page['NextToken']
    TRACE.unlink(missing_ok=True)


if __name__ == '__main__':
    phase, = sys.argv[1:]
    check(phase in ('healthy', 'incident'), 'unknown phase')
    {'healthy': healthy, 'incident': incident}[phase]()
