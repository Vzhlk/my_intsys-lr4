"""Bundle partial or complete results for transfer; no model/venv/credentials."""
import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import time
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
    with out.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    result = {'path': str(out), 'bytes': out.stat().st_size, 'sha256': digest}
    backup_root = os.environ.get('LR4_BACKUP_DIR')
    if backup_root:
        folder = Path(backup_root)
        folder.mkdir(parents=True, exist_ok=True)
        backup = folder / f'{out.stem}-{time.time_ns()}.zip'
        with out.open('rb') as src, backup.open('xb') as dst:
            shutil.copyfileobj(src, dst)
        with backup.open('rb') as stream:
            backup_digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if backup_digest != digest:
            raise SystemExit('Backup hash mismatch: retain the original local archive')
        result.update(backup_path=str(backup), backup_sha256=backup_digest)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
