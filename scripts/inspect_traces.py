"""Summarize saved episodes for manual review; never execute tools or model calls."""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
from lr4.tracking import dump


def read_lines(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    run = Path(args.run)
    rows = read_lines(run / 'results.jsonl')
    pairs = [(r['task_id'], r['mode']) for r in rows]
    if len(set(pairs)) != len(pairs):
        raise SystemExit('Duplicate episodes: inspect the source before analysis')
    episodes = []
    for row in rows:
        events = read_lines(run / row['trace_file'])
        completed = [e for e in events if e['kind'] == 'model' and e.get('status') == 'ok']
        tools = [e for e in events if e['kind'] == 'tool']
        cumulative = 0
        inputs = []
        for event in completed:
            cumulative += event['input_tokens']
            inputs.append({'event': event['event'], 'phase': event['phase'],
                           'input_tokens': event['input_tokens'],
                           'cumulative_input_tokens': cumulative,
                           'output_tokens': event['output_tokens'],
                           'counted_input_tokens': event['counted_input_tokens']})
        issues = []
        if sum(e['output_tokens'] for e in completed) != row['output_tokens']:
            issues.append('output token total differs from saved record')
        if cumulative != row['input_tokens']:
            issues.append('input token total differs from saved record')
        if len(tools) != row['tool_calls']:
            issues.append('tool attempt total differs from saved record')
        if not events or events[-1]['kind'] != 'final':
            issues.append('missing final trace event')
        if any(e['input_tokens'] != e['counted_input_tokens'] for e in completed):
            issues.append('server tokenizer mismatch')
        episodes.append({
            'record': row, 'input_growth': inputs, 'integrity_issues': issues,
            'query': next((e['messages'][1]['content'] for e in events
                           if e['kind'] == 'model' and len(e.get('messages', [])) > 1), None),
            'fixed_plan': next((e['steps'] for e in events if e['kind'] == 'fixed_plan'), None),
            'actions': [{**{k: e.get(k) for k in ('event', 'name', 'arguments', 'error', 'allowed_tool')},
                         'result_excerpt': e.get('result', '')[:700],
                         'excerpt_truncated': len(e.get('result', '')) > 700}
                        for e in tools],
            'protocol_errors': [e for e in events if e['kind'] in ('step_failed', 'plan_validation')
                                or e['kind'] == 'model' and e.get('status') != 'ok'],
        })
    by_task = {}
    for row in rows:
        by_task.setdefault(row['task_id'], {})[row['mode']] = row['success']
    paired = {key: [] for key in ('both_success', 'react_only', 'plan_only', 'both_failed')}
    for task, results in by_task.items():
        if set(results) != {'react', 'plan'}:
            continue
        a, b = results['react'], results['plan']
        key = 'both_success' if a and b else 'react_only' if a else 'plan_only' if b else 'both_failed'
        paired[key].append(task)
    dump(args.output, {'run': run.name, 'episodes': episodes, 'paired_task_ids': paired,
                       'note': 'Candidates for manual trace review, not automatic causal conclusions.'})
    print(json.dumps({'episodes': len(rows), 'paired_task_ids': paired,
                      'integrity_issues': sum(len(e['integrity_issues']) for e in episodes)}, indent=2))


if __name__ == '__main__':
    main()
