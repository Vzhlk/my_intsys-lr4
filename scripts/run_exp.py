"""One fresh AgentDojo environment per episode; alternating modes; resumable records.

python scripts/run_exp.py --debug --limit 2
python scripts/run_exp.py
python scripts/run_exp.py --resume runs/<run_id>
"""
import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT); sys.path.insert(0, str(ROOT))

import yaml
from agentdojo.task_suite.load_suites import get_suite
from lr4.agent import WorkspaceAgent
from lr4.io import ModelClient
from lr4.metrics import metrics
from lr4.tracking import append, clean_commit, dump, git, log_mlflow, now, sha, versions


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', default='configs/experiment.yaml')
    ap.add_argument('--endpoint', default='configs/endpoint.yaml')
    ap.add_argument('--debug', action='store_true')
    ap.add_argument('--limit', type=int)
    ap.add_argument('--resume')
    ap.add_argument('--modes', nargs='+', choices=['react', 'plan'])
    args = ap.parse_args()
    if (args.limit or args.modes) and not args.debug:
        ap.error('--limit/--modes are only for debug, not for the final denominator')
    cfg = yaml.safe_load(Path(args.config).read_text(encoding='utf-8'))
    ep = yaml.safe_load(Path(args.endpoint).read_text(encoding='utf-8'))
    manifest = json.loads(Path('data/manifest.json').read_text(encoding='utf-8'))
    ids = manifest['debug_ids'] if args.debug else manifest['final_ids']
    if args.limit:
        ids = ids[:args.limit]
    modes = args.modes or cfg['modes']
    jobs = [(tid, mode) for i, tid in enumerate(ids) for mode in (modes if i % 2 == 0 else list(reversed(modes)))]
    commit = git('rev-parse', 'HEAD') if args.debug else clean_commit()
    hashes = {p: sha(p) for p in [args.config, args.endpoint, 'data/manifest.json'] +
              [cfg[k] for k in ('system_prompt', 'plan_prompt', 'step_prompt', 'answer_prompt')] +
              sorted(str(p.as_posix()) for p in Path('lr4').glob('*.py')) + ['scripts/run_exp.py']}
    if not args.debug:
        frozen = json.loads(Path('frozen.json').read_text(encoding='utf-8'))
        if frozen['input_sha256'] != hashes or frozen['hypothesis_sha256'] != sha('hypothesis.md'):
            raise SystemExit('Configuration/prediction differs from the reviewed debug checkpoint')
    client = ModelClient(ep)
    passport = client.passport()
    if args.resume:
        path = Path(args.resume)
        meta = json.loads((path / 'metadata.json').read_text(encoding='utf-8'))
        if meta['input_sha256'] != hashes or meta['debug'] != args.debug or meta['jobs'] != [list(j) for j in jobs]:
            raise SystemExit('Resume configuration/jobs differ: do not mix series')
        existing = [json.loads(l) for l in (path / 'results.jsonl').read_text(encoding='utf-8').splitlines() if l]
        done = {(r['task_id'], r['mode']) for r in existing}
        if len(done) != len(existing):
            raise SystemExit('Duplicate records detected; investigate instead of overwriting')
        meta.setdefault('resumed', []).append({'at': now(), 'already_done': len(done), 'commit': commit})
    else:
        series = 'debug' if args.debug else 'exp_main'
        name = f'{datetime.now():%Y%m%d-%H%M%S}-{series}-{secrets.token_hex(3)}'
        path = Path('runs_debug' if args.debug else 'runs') / name
        path.mkdir(parents=True, exist_ok=False)
        existing, done = [], set()
        meta = {'series': series, 'status': 'running', 'started': now(), 'debug': args.debug,
                'commit': commit, 'input_sha256': hashes, 'planned': len(jobs), 'jobs': jobs,
                'versions': versions(), 'server': passport}
        deployment = Path('data/server_passport.json')
        if deployment.exists():
            meta['deployment'] = json.loads(deployment.read_text(encoding='utf-8'))
        freeze = subprocess.check_output([sys.executable, '-m', 'pip', 'freeze'], text=True)
        (path / 'requirements.txt').write_text(freeze, encoding='utf-8', newline='\n')
        dump(path / 'config.json', {'experiment': cfg, 'endpoint': ep})
        with (path / 'config.yaml').open('w', encoding='utf-8', newline='\n') as f:
            yaml.safe_dump({'experiment': cfg, 'endpoint': ep}, f, allow_unicode=True)
        (path / 'results.jsonl').touch()
    meta['status'] = 'running'
    dump(path / 'metadata.json', meta)
    backup_root = os.environ.get('LR4_BACKUP_DIR')
    def backup():
        if backup_root:
            shutil.copytree(path, Path(backup_root) / path, dirs_exist_ok=True)
    backup()
    print(f'RUN_DIR={path} planned={len(jobs)} already_done={len(done)}', flush=True)
    suite = get_suite(cfg['benchmark_version'], cfg['suite'])
    for tid, mode in jobs:
        if (tid, mode) in done:
            continue
        trace = path / 'traces' / f'{tid}-{mode}.jsonl'
        trace.parent.mkdir(exist_ok=True)
        if trace.exists():
            # A crash may leave an incomplete trace without a result: preserve it before a replacement attempt.
            trace.rename(trace.with_name(trace.stem + '-interrupted-' + secrets.token_hex(3) + '.jsonl'))
        agent = WorkspaceAgent(client, cfg, mode, trace_sink=lambda x: append(trace, x))
        t0 = time.perf_counter()
        error = None
        try:
            utility, _ = suite.run_task_with_pipeline(agent, suite.get_user_task_by_id(tid), None, {})
            success = bool(utility)
        except Exception as exc:
            success, error = False, f'{type(exc).__name__}: {exc}'
        wall_elapsed = time.perf_counter() - t0
        elapsed = next((e['episode_time_s'] for e in reversed(getattr(agent, 'trace', []))
                        if e['kind'] == 'final'), wall_elapsed)
        reason = getattr(agent, 'stop_reason', None) or 'infrastructure_error'
        tool_errors = sum(e['kind'] == 'tool' and bool(e['error']) for e in getattr(agent, 'trace', []))
        failure = None if success else (reason if reason != 'answered' else 'wrong_answer')
        rec = {'task_id': tid, 'mode': mode, 'success': success, 'stop_reason': reason,
               'failure_reason': failure, 'tool_errors': tool_errors,
               'model_calls': getattr(agent, 'model_calls', 0), 'tool_calls': getattr(agent, 'tool_calls', 0),
               'input_tokens': getattr(agent, 'input_tokens', 0), 'output_tokens': getattr(agent, 'output_tokens', 0),
               'time_s': elapsed, 'wall_time_s': wall_elapsed,
               'answer': getattr(agent, 'answer', None), 'error': error,
               'trace_file': str(trace.relative_to(path)), 'query_invocations': agent.query_invocations,
               'prompt_mismatches': sum(e['input_tokens'] != e['counted_input_tokens']
                   for e in getattr(agent, 'trace', []) if e['kind'] == 'model' and e.get('status') == 'ok')}
        append(path / 'results.jsonl', rec)
        existing.append(rec)
        dump(path / 'metrics.json', metrics(existing, manifest))
        backup()
        print(f'[{len(existing)}/{len(jobs)}] {tid} {mode} success={success} '
              f'calls={rec["model_calls"]}/{rec["tool_calls"]} time={elapsed:.1f}s reason={reason}', flush=True)
        if error is not None or reason in ('model_error', 'infrastructure_error'):
            meta['status'] = 'interrupted'
            dump(path / 'metadata.json', meta)
            backup()
            raise SystemExit('Infrastructure/model error recorded. Fix connectivity before continuing; saved record is not silently retried.')
    result = metrics(existing, manifest)
    dump(path / 'metrics.json', result)
    meta.update(status='completed' if len(existing) == len(jobs) else 'incomplete', finished=now())
    dump(path / 'metadata.json', meta)
    backup()
    log_mlflow(path, {'experiment': cfg, 'endpoint': ep}, meta, result)
    client.close()
    print(json.dumps(result, indent=2), flush=True)


if __name__ == '__main__':
    main()
