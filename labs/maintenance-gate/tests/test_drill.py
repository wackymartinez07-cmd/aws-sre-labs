import json
import os

from sandbox import WORK, aws
from src import drill


def test_each_execution_and_history():
    phase = os.environ['LAB_PHASE']
    assert phase in ('healthy', 'incident')
    getattr(drill, phase)()

    client = aws('stepfunctions')
    executions = json.loads((WORK / f'executions-{phase}.json').read_text())
    assert set(executions) == {case['name'] for case in drill.CASES[phase]}
    for case in drill.CASES[phase]:
        arn = executions[case['name']]
        execution = client.describe_execution(executionArn=arn)
        assert json.loads(execution['input']) == case['input']
        args = {'executionArn': arn}
        events = []
        while True:
            page = client.get_execution_history(**args)
            events.extend(page['events'])
            if not page.get('nextToken'):
                break
            args['nextToken'] = page['nextToken']
        entered = [event['stateEnteredEventDetails']['name'] for event in events
                   if event['type'] == 'PassStateEntered']
        if 'error' in case:
            assert execution['status'] == 'FAILED'
            assert 'Proceed' not in entered
            failures = [event['executionFailedEventDetails']['error'] for event in events
                        if event['type'] == 'ExecutionFailed']
            assert failures == [case['error']]
        else:
            assert execution['status'] == 'SUCCEEDED'
            assert json.loads(execution['output']) == 'PROCEED'
            assert entered == ['Proceed']
