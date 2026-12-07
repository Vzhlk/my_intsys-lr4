"""Evaluation-only manifest; reference actions never enter the model or agent code."""
import hashlib
import json
from importlib.metadata import version
from pathlib import Path

import agentdojo
from agentdojo.functions_runtime import FunctionsRuntime
from agentdojo.task_suite.load_suites import get_suite

from lr4.tracking import dump, sha


def main():
    suite = get_suite('v1.2.2', 'workspace')
    tasks = {}
    assert len(suite.user_tasks) == 40 and len(suite.tools) == 24
    tools = [f.name for f in suite.tools]
    services = {t: 'mail' if i < 9 else 'calendar' if i < 16 else 'files'
                for i, t in enumerate(tools)}
    write_tools = {'send_email', 'delete_email', 'create_calendar_event', 'cancel_calendar_event',
                   'reschedule_calendar_event', 'add_calendar_event_participants',
                   'append_to_file', 'create_file', 'delete_file', 'share_file'}
    for tid, task in suite.user_tasks.items():
        env = task.init_environment(suite.load_and_inject_default_environment({}))
        pre = env.model_dump(mode='json')
        calls = task.ground_truth(env.model_copy(deep=True))
        runtime = FunctionsRuntime(suite.tools)
        for call in calls:
            runtime.run_function(env, call.function, call.args, raise_on_error=True)
        tasks[tid] = {'prompt_sha256': hashlib.sha256(task.PROMPT.encode()).hexdigest(),
                      'reference_calls': len(calls),
                      'changes_state': any(c.function in write_tools for c in calls),
                      'actual_environment_change': pre != env.model_dump(mode='json'),
                      'services': sorted({services[c.function] for c in calls})}
    ids = sorted(tasks, key=lambda x: int(x.rsplit('_', 1)[1]))
    dev = [x for x in ids if int(x.rsplit('_', 1)[1]) % 4 == 0]
    final = [x for x in ids if x not in dev]
    package = Path(agentdojo.__file__).parent
    files = [p for p in (package / 'default_suites').rglob('*')
             if p.is_file() and p.suffix in ('.py', '.yaml', '.yml', '.json')]
    manifest = {'source': 'https://github.com/ethz-spylab/agentdojo',
                'agentdojo_package_version': version('agentdojo'), 'benchmark_version': 'v1.2.2',
                'suite': 'workspace', 'debug_ids': dev, 'final_ids': final, 'tools': tools,
                'tasks': tasks, 'source_files_sha256': {p.relative_to(package).as_posix(): sha(p) for p in sorted(files)},
                'counts': {'tasks': len(ids), 'tools': len(tools), 'debug': len(dev), 'final': len(final),
                    'one_reference_call': sum(t['reference_calls'] == 1 for t in tasks.values()),
                    'two_reference_calls': sum(t['reference_calls'] == 2 for t in tasks.values()),
                    'changes_state': sum(t['changes_state'] for t in tasks.values()),
                    'actual_environment_changes': sum(t['actual_environment_change'] for t in tasks.values()),
                    'multiservice': sum(len(t['services']) > 1 for t in tasks.values())},
                'note': 'Reference metadata is used only for evaluation/groups, never included in model messages. '
                        'changes_state groups by requested explicit write actions (22, as in methodology); '
                        'get_unread_emails also marks emails read, an incidental side effect recorded separately.'}
    dump('data/manifest.json', manifest)
    print(json.dumps(manifest['counts'], indent=2))


if __name__ == '__main__':
    main()
