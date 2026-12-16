import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

from sandbox import WORK, aws, check, output, poll

DB = WORK / 'sink.sqlite'
BATCH = WORK / 'batch.json'


def state():
    with sqlite3.connect(DB) as db:
        rows = db.execute('SELECT sequence,value FROM sink ORDER BY rowid').fetchall()
        checkpoint = db.execute('SELECT sequence FROM cursor').fetchone()
    return rows, checkpoint[0] if checkpoint else None


def consume(mode):
    client = aws('kinesis')
    batch = json.loads(BATCH.read_text())
    _, checkpoint = state()
    args = {'StreamName': output('stream'), 'ShardId': batch['shard'], 'ShardIteratorType': 'TRIM_HORIZON'}
    if checkpoint:
        args.update(ShardIteratorType='AFTER_SEQUENCE_NUMBER', StartingSequenceNumber=checkpoint)
    cursor = client.get_shard_iterator(**args)['ShardIterator']
    db = sqlite3.connect(DB)
    duplicates = 0
    def next_record():
        nonlocal cursor
        result = client.get_records(ShardIterator=cursor, Limit=1)
        cursor = result['NextShardIterator']
        return result['Records']
    if mode == 'empty':
        check(not next_record(), 'unexpected fourth record')
        return
    for _ in range(2 if mode == 'restart' else 1):
        record, = poll(next_record)
        seq = record['SequenceNumber']
        with db:
            inserted = db.execute('INSERT INTO sink VALUES (?, ?, ?) ON CONFLICT(shard,sequence) DO NOTHING',
                                  (batch['shard'], seq, int(record['Data']))).rowcount
        if mode == 'crash':
            os._exit(71)  # Sink commit survived. The next transaction never ran.
        with db:
            db.execute('INSERT INTO cursor VALUES (?, ?) ON CONFLICT(shard) DO UPDATE SET sequence=excluded.sequence',
                       (batch['shard'], seq))
        duplicates += 1 - inserted
    if mode == 'restart':
        check(duplicates == 1, 'the restarted process must see exactly one replay')


def worker(mode):
    result = subprocess.run([sys.executable, '-m', 'src.drill', 'worker', mode], timeout=30)
    check(result.returncode == (71 if mode == 'crash' else 0), f'{mode}: worker exit {result.returncode}')


def healthy():
    batch = json.loads(Path('fixtures/batch.json').read_text())
    client = aws('kinesis')
    records = [client.put_record(StreamName=output('stream'), PartitionKey=batch['partition'], Data=str(v).encode())
               for v in batch['values']]
    shard, = {r['ShardId'] for r in records}
    sequences = [r['SequenceNumber'] for r in records]
    BATCH.write_text(json.dumps({'shard': shard, 'sequences': sequences}))
    with sqlite3.connect(DB) as db:
        db.execute('CREATE TABLE sink(shard TEXT, sequence TEXT, value INTEGER, PRIMARY KEY(shard, sequence))')
        db.execute('CREATE TABLE cursor(shard TEXT PRIMARY KEY, sequence TEXT)')
    worker('first')
    check(state() == ([(sequences[0], 2)], sequences[0]), 'wrong first checkpoint')
    print('Published 2, 3, 5 on one shard. The first write and checkpoint agree.')


def incident():
    seq = json.loads(BATCH.read_text())['sequences']
    worker('crash')
    check(state() == ([(seq[0], 2), (seq[1], 3)], seq[0]), 'crash did not leave checkpoint behind')
    print('Consumer stopped after write 2. The sink has two rows; the cursor still points at record 1.')
    worker('restart')
    expected = (list(zip(seq, [2, 3, 5])), seq[2])
    check(state() == expected, 'restart skipped or duplicated a write')
    worker('empty')
    check(state() == expected, 'empty read moved the cursor')
    print('Restarted AFTER_SEQUENCE_NUMBER. Suppressed one replay: 3 rows, sum 10. Empty read kept checkpoint 3.')


def cleanup():
    DB.unlink(missing_ok=True)
    BATCH.unlink(missing_ok=True)


if __name__ == '__main__':
    if sys.argv[1] == 'worker':
        consume(sys.argv[2])
    else:
        {'healthy': healthy, 'incident': incident}[sys.argv[1]]()
