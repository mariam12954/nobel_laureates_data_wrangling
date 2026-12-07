"""M4 audit writers. No raw-file mutation."""
import csv
import json
from pathlib import Path


def write_rows(path, rows, fields):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction='raise')
        writer.writeheader()
        writer.writerows(rows)


def write_jsonl(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n')


class ChangeLog:
    fields = ['step', 'column', 'rule', 'rows_affected', 'before_example', 'after_example', 'granularity']
    event_fields = ['step', 'column', 'rule', 'record_id', 'source_file', 'source_row', 'before', 'after']

    def __init__(self):
        self.events = []
        self.summary = []

    def add(self, step, column, rule, events, granularity):
        events = list(events)
        self.summary.append(dict(zip(self.fields, [step, column, rule, len(events),
            events[0][3] if events else '', events[0][4] if events else '', granularity])))
        for record_id, source, row, before, after in events:
            self.events.append(dict(zip(self.event_fields, [step, column, rule, record_id, source, row, before, after])))

    def save(self, reports):
        write_rows(Path(reports) / 'cleaning_changelog.csv', self.summary, self.fields)
        write_rows(Path(reports) / 'm4_record_changes.csv', self.events, self.event_fields)
