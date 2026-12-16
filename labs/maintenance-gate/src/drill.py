import json
from pathlib import Path
import sys

from sandbox import WORK, aws, check, output, poll

CASES = json.loads((Path(__file__).resolve().parents[1] / 'fixtures/cases.json').read_text())


def history(client, arn):
    args = {'executionArn': arn}
    events = []
    while True:
        page = client.get_execution_history(**args)
        events.extend(page['events'])
        if not page.get('nextToken'):
            return events
        args['nextToken'] = page['nextToken']


def run(phase):
    client = aws('stepfunctions')
    executions = {}
    for case in CASES[phase]:
        arn = client.start_execution(stateMachineArn=output('state_machine_arn'),
                                     input=json.dumps(case['input']))['executionArn']
        observed = poll(lambda: client.describe_execution(executionArn=arn),
                        lambda value: value['status'] != 'RUNNING')
        terminal = 'ExecutionFailed' if 'error' in case else 'ExecutionSucceeded'
        events = poll(lambda: history(client, arn), lambda rows: any(e['type'] == terminal for e in rows))
        passed = [e for e in events if e['type'] == 'PassStateEntered'
                  and e.get('stateEnteredEventDetails', {}).get('name') == 'Proceed']
        if 'error' in case:
            check(observed['status'] == 'FAILED' and not passed, f"{case['name']}: blocked run reached pass")
            failure = next(e for e in events if e['type'] == 'ExecutionFailed')
            check(failure['executionFailedEventDetails']['error'] == case['error'],
                  f"{case['name']}: wrong error")
        else:
            check(observed['status'] == 'SUCCEEDED' and json.loads(observed['output']) == case['result']
                  and len(passed) == 1, f"{case['name']}: expected proceed")
        executions[case['name']] = arn
        print(f"{case['name']}: {case.get('error', case.get('result'))}")
    (WORK / f'executions-{phase}.json').write_text(json.dumps(executions))


def healthy():
    run('healthy')


def incident():
    run('incident')


def cleanup():
    client = aws('stepfunctions')
    args = {'stateMachineArn': output('state_machine_arn'), 'statusFilter': 'RUNNING'}
    running = []
    while True:
        page = client.list_executions(**args)
        running.extend(row['executionArn'] for row in page['executions'])
        if not page.get('nextToken'):
            break
        args['nextToken'] = page['nextToken']
    for arn in running:
        client.stop_execution(executionArn=arn, error='Cleanup', cause='Owned sandbox is ending')
    poll(lambda: client.list_executions(stateMachineArn=output('state_machine_arn'),
                                        statusFilter='RUNNING')['executions'], lambda rows: not rows)
    for phase in ('healthy', 'incident'):
        (WORK / f'executions-{phase}.json').unlink(missing_ok=True)


if __name__ == '__main__':
    phase, = sys.argv[1:]
    check(phase in ('healthy', 'incident'), 'unknown phase')
    {'healthy': healthy, 'incident': incident}[phase]()
