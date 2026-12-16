import json
import os

from sandbox import WORK, aws, output
from src import drill


def read_pages(client, timestamp, pattern=None):
    args = {'logGroupName': output('log_group'), 'startTime': timestamp, 'endTime': timestamp, 'limit': 1}
    if pattern is not None:
        args['filterPattern'] = pattern
    events, tokens = [], set()
    pages = 0
    while True:
        result = client.filter_log_events(**args)
        pages += 1
        events.extend(result['events'])
        token = result.get('nextToken')
        if not token:
            return events, pages
        assert token not in tokens
        tokens.add(token)
        args['nextToken'] = token


def test_filtered_incident_and_healthy_traffic():
    phase = os.environ['LAB_PHASE']
    assert phase in ('healthy', 'incident')
    getattr(drill, phase)()

    client = aws('logs')
    windows = json.loads((WORK / 'log-windows.json').read_text())
    before, _ = read_pages(client, windows['before'])
    assert len(before) == 2
    assert not read_pages(client, windows['before'], drill.PATTERN)[0]
    if phase == 'incident':
        all_events, _ = read_pages(client, windows['incident'])
        messages = [json.loads(event['message']) for event in all_events]
        assert sorted((row['service'], row['status']) for row in messages) == [
            ('api', 200), ('api', 502), ('api', 503), ('worker', 500)]
        failed, pages = read_pages(client, windows['incident'], drill.PATTERN)
        assert pages >= 2
        assert sorted(json.loads(event['message'])['request_id'] for event in failed) == [
            'request-502', 'request-503']
        assert {event['logStreamName'] for event in failed} == {'api-a', 'api-b'}
        after, _ = read_pages(client, windows['after'])
        assert len(after) == 2
        assert not read_pages(client, windows['after'], drill.PATTERN)[0]
