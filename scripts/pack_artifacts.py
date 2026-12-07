"""Bundle partial or complete results for transfer; no model/venv/credentials."""
import argparse
import hashlib
import json
import os
import sqlite3
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--output', default='lr4_artifacts.zip')
    args = ap.parse_args()
    files = [p for base in ['runs', 'runs_debug', 'mlruns', 'data'] if Path(base).exists()
             for p in Path(base).rglob('*') if p.is_file()]
    files += [Path(p) for p in ['hypothesis.md', 'frozen.json', 'debug_review.md'] if Path(p).exists()]
    # SQLite backup API captures a consistent database even if the UI is open.
    temp = None
    if Path('mlflow.db').exists():
        temp = Path('logs/mlflow_snapshot.db'); temp.parent.mkdir(exist_ok=True)
        with sqlite3.connect('mlflow.db') as src, sqlite3.connect(temp) as dest:
            src.backup(dest)
    out = Path(args.output)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.as_posix())
        if temp:
            z.write(temp, 'mlflow.db')
        z.writestr('TRANSFER_STATUS.txt', 'May contain only debug or partial runs. Inspect metadata.json before claiming completion.\n')
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
    print(json.dumps({'path': str(out), 'bytes': out.stat().st_size,
                      'sha256': hashlib.file_digest(out.open('rb'), 'sha256').hexdigest()}))


if __name__ == '__main__':
    main()
