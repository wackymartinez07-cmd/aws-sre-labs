import os
import sqlite3

from sandbox import WORK, aws, output
from src import drill


def test_consumer_replay():
    phase = os.environ['LAB_PHASE']
    {'healthy': drill.healthy, 'incident': drill.incident}[phase]()
    stream = output('stream')
    client = aws('kinesis')
    shard, = client.describe_stream(StreamName=stream)['StreamDescription']['Shards']
    cursor = client.get_shard_iterator(StreamName=stream, ShardId=shard['ShardId'], ShardIteratorType='TRIM_HORIZON')
    records = client.get_records(ShardIterator=cursor['ShardIterator'])['Records']
    assert [int(r['Data']) for r in records] == [2, 3, 5]
    count = 1 if phase == 'healthy' else 3
    with sqlite3.connect(WORK / 'sink.sqlite') as db:
        assert db.execute('SELECT count(*),sum(value) FROM sink').fetchone() == (count, 2 if count == 1 else 10)
        assert db.execute('SELECT shard,sequence FROM cursor').fetchall() == [(shard['ShardId'], records[count-1]['SequenceNumber'])]
        assert db.execute('SELECT sequence FROM sink ORDER BY rowid').fetchall() == [(r['SequenceNumber'],) for r in records[:count]]
