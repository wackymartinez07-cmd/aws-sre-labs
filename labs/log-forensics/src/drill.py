import json
from pathlib import Path
import sys
import time

from botocore.exceptions import ClientError
from sandbox import WORK, aws, check, output, poll

EVENTS = json.loads((Path(__file__).resolve().parents[1] / 'fixtures/events.json').read_text())
STREAMS = ('api-a', 'api-b')
PATTERN = '{ $.service = "api" && $.status >= 500 }'
WINDOWS = WORK / 'log-windows.json'


def write_events(client, name, timestamp):
    for stream in STREAMS:
        rows = [{k: v for k, v in row.items() if k != 'stream'} for row in EVENTS[name] if row['stream'] == stream]
        if rows:
            client.put_log_events(logGroupName=output('log_group'), logStreamName=stream,
                                  logEvents=[{'timestamp': timestamp, 'message': json.dumps(row)} for row in rows])


def query(client, timestamp, filtered=True):
    args = {'logGroupName': output('log_group'), 'startTime': timestamp, 'endTime': timestamp, 'limit': 1}
    if filtered:
        args['filterPattern'] = PATTERN
    rows, tokens = [], set()
    pages = 0
    while True:
        page = client.filter_log_events(**args)
        pages += 1
        rows.extend(page['events'])
        token = page.get('nextToken')
        if not token:
            return rows, pages
        check(token not in tokens, 'log pagination repeated a token')
        tokens.add(token)
        args['nextToken'] = token


def healthy():
    client = aws('logs')
    for stream in STREAMS:
        client.create_log_stream(logGroupName=output('log_group'), logStreamName=stream)
    first = int(time.time() * 1000) - 5000
    write_events(client, 'before', first)
    poll(lambda: query(client, first, False)[0], lambda rows: len(rows) == len(EVENTS['before']))
    check(not query(client, first)[0], 'healthy baseline contains API errors')
    WINDOWS.write_text(json.dumps({'before': first}))
    print('healthy: traffic present and no API 5xx matches')


def incident():
    client = aws('logs')
    windows = json.loads(WINDOWS.read_text())
    windows.update(incident=windows['before'] + 1000, after=windows['before'] + 2000)
    write_events(client, 'incident', windows['incident'])
    rows, pages = poll(lambda: query(client, windows['incident']), lambda value: len(value[0]) == 2)
    ids = [json.loads(row['message'])['request_id'] for row in rows]
    check(sorted(ids) == ['request-502', 'request-503'] and len(set(ids)) == 2 and pages >= 2,
          'filtered pages did not contain both failing API requests exactly once')
    check({row['logStreamName'] for row in rows} == set(STREAMS), 'failed requests did not span both streams')
    print(f'incident: found {", ".join(sorted(ids))} across {pages} pages')
    write_events(client, 'after', windows['after'])
    traffic = poll(lambda: query(client, windows['after'], False)[0],
                   lambda found: len(found) == len(EVENTS['after']))
    check(traffic and not query(client, windows['after'])[0], 'recovery window is empty or contains API errors')
    WINDOWS.write_text(json.dumps(windows))
    print('recovery: new traffic present; no API 5xx matches')


def cleanup():
    client = aws('logs')
    group = output('log_group')
    for stream in STREAMS:
        try:
            page = client.describe_log_streams(logGroupName=group, logStreamNamePrefix=stream)
            if any(row['logStreamName'] == stream for row in page['logStreams']):
                client.delete_log_stream(logGroupName=group, logStreamName=stream)
        except ClientError as exc:
            if exc.response['Error']['Code'] != 'ResourceNotFoundException':
                raise
    WINDOWS.unlink(missing_ok=True)


if __name__ == '__main__':
    phase, = sys.argv[1:]
    check(phase in ('healthy', 'incident'), 'unknown phase')
    {'healthy': healthy, 'incident': incident}[phase]()
