"""Freeze a reviewed full debug series and prediction, before any final task."""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT); sys.path.insert(0, str(ROOT))
from lr4.tracking import dump, now, sha


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--debug-run', required=True)
    ap.add_argument('--review-notes', required=True, help='Path to actual human/assistant review notes, not a yes/no flag')
    args = ap.parse_args()
    path = Path(args.debug_run)
    meta = json.loads((path / 'metadata.json').read_text(encoding='utf-8'))
    rows = [json.loads(x) for x in (path / 'results.jsonl').read_text(encoding='utf-8').splitlines() if x]
    manifest = json.loads(Path('data/manifest.json').read_text(encoding='utf-8'))
    expected = {(t, m) for t in manifest['debug_ids'] for m in ['react', 'plan']}
    actual = {(r['task_id'], r['mode']) for r in rows}
    assert meta['debug'] and meta['status'] == 'completed' and len(rows) == 20 and actual == expected
    assert all(r['error'] is None and r['query_invocations'] == 1 and r['prompt_mismatches'] == 0 for r in rows)
    assert all(r['stop_reason'] not in ('model_error', 'infrastructure_error') for r in rows), 'Resolve infrastructure errors before freezing'
    assert all(sha(p) == h for p, h in meta['input_sha256'].items()), 'Debug conditions changed'
    assert Path('hypothesis.md').exists(), 'Write the prediction before freezing'
    assert len(Path(args.review_notes).read_text(encoding='utf-8').strip()) >= 100, 'Actual trace review is required'
    dest = Path('results/debug') / path.name
    shutil.copytree(path, dest, dirs_exist_ok=True)
    dump('frozen.json', {'frozen_at': now(), 'debug_run': path.name,
                        'input_sha256': meta['input_sha256'], 'hypothesis_sha256': sha('hypothesis.md'),
                        'review_notes_sha256': sha(args.review_notes),
                        'debug_results_sha256': sha(path / 'results.jsonl')})
    print('frozen.json saved. Commit prediction, review notes and frozen.json before the final series.')


if __name__ == '__main__':
    main()
