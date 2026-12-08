"""Replay recorded calls in fresh simulated AgentDojo environments, without LLM/API.

This verifies saved utility and identifies state differences; it is not a new
agent attempt and never substitutes the recorded experimental results.
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

from agentdojo.functions_runtime import FunctionsRuntime
from agentdojo.task_suite.load_suites import get_suite
from lr4.tracking import dump


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    ap.add_argument('--output', required=True)
    args = ap.parse_args()
    run = Path(args.run)
    suite = get_suite('v1.2.2', 'workspace')
    runtime = FunctionsRuntime(suite.tools)
    rows = [json.loads(l) for l in (run / 'results.jsonl').read_text(encoding='utf-8').splitlines() if l]
    output = []
    for row in rows:
        task = suite.user_tasks[row['task_id']]
        env = task.init_environment(suite.load_and_inject_default_environment({}))
        before = env.model_copy(deep=True)
        events = [json.loads(l) for l in (run / row['trace_file']).read_text(encoding='utf-8').splitlines() if l]
        errors = []
        for event in events:
            if event['kind'] != 'tool':
                continue
            if event.get('allowed_tool') and event['name'] != event['allowed_tool']:
                continue  # Recorded permission denial must not be executed on replay.
            try:
                runtime.run_function(env, event['name'], event['arguments'], raise_on_error=True)
                error = None
            except Exception as exc:
                error = f'{type(exc).__name__}: {exc}'
            if bool(error) != bool(event.get('error')):
                errors.append({'event': event['event'], 'saved_error': event.get('error'), 'replay_error': error})
        utility = bool(task.utility(row['answer'] or '', before, env, strict=True))
        changed = [key for key in type(before).model_fields if getattr(before, key) != getattr(env, key)]
        output.append({'task_id': row['task_id'], 'mode': row['mode'],
                       'saved_utility': row['success'], 'replayed_utility': utility,
                       'utility_matches': utility == row['success'],
                       'changed_services': changed, 'tool_error_mismatches': errors})
    result = {'note': 'Offline replay of saved actions in the public simulated benchmark; no model calls.',
              'episodes': output, 'utility_mismatches': sum(not x['utility_matches'] for x in output),
              'tool_error_mismatches': sum(len(x['tool_error_mismatches']) for x in output)}
    dump(args.output, result)
    print(json.dumps({k: v for k, v in result.items() if k != 'episodes'}))


if __name__ == '__main__':
    main()
