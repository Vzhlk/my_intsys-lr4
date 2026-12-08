"""Make a separate portable MLflow copy; preserve the transferred SQLite source."""
import argparse
import sqlite3
import zipfile
from pathlib import Path, PurePosixPath


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--archive', default='artifacts/lr4_artifacts.zip')
    ap.add_argument('--output', default='mlflow_local')
    args = ap.parse_args()
    out = Path(args.output).resolve()
    if out.exists():
        raise SystemExit('Output already exists; choose a new directory, do not overwrite a database')
    with zipfile.ZipFile(args.archive) as z:
        if z.testzip() is not None:
            raise SystemExit('Damaged archive')
        selected = [n for n in z.namelist() if n == 'mlflow.db' or n.startswith('mlruns/')]
        for name in selected:
            p = PurePosixPath(name)
            if p.is_absolute() or '..' in p.parts or '\\' in name:
                raise SystemExit('Unsafe archive path')
        if 'mlflow.db' not in selected:
            raise SystemExit('Database missing')
        out.mkdir(parents=True, exist_ok=False)
        for name in selected:
            z.extract(name, out)
    old = '/content/intsys-lr4/mlruns'
    prefix = (out / 'mlruns').as_uri()
    with sqlite3.connect(out / 'mlflow.db') as c:
        for table, field in [('experiments', 'artifact_location'), ('runs', 'artifact_uri')]:
            c.execute(f'UPDATE {table} SET {field} = ? || substr({field}, ?) WHERE {field} LIKE ?',
                      (prefix, len(old) + 1, old + '/%'))
        locations = c.execute('SELECT artifact_uri FROM runs').fetchall()
        assert all(v.startswith(prefix + '/') for (v,) in locations)
    print('Derived local copy:', out)
    print('Original ZIP/database unchanged. Start from the project directory:')
    print(f'python -m mlflow ui --backend-store-uri sqlite:///{out.as_posix()}/mlflow.db --port 5000')


if __name__ == '__main__':
    main()
