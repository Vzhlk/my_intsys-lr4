"""Recompute report tables after a complete final series; never invent missing records."""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT); sys.path.insert(0, str(ROOT))
from lr4.metrics import metrics
from lr4.tracking import dump


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    args = ap.parse_args()
    path = Path(args.run)
    meta = json.loads((path / 'metadata.json').read_text(encoding='utf-8'))
    rows = [json.loads(x) for x in (path / 'results.jsonl').read_text(encoding='utf-8').splitlines() if x]
    manifest = json.loads(Path('data/manifest.json').read_text(encoding='utf-8'))
    expected = {(t, m) for t in manifest['final_ids'] for m in ['react', 'plan']}
    assert not meta['debug'] and meta['status'] == 'completed'
    assert len(rows) == 60 and {(r['task_id'], r['mode']) for r in rows} == expected
    result = metrics(rows, manifest)
    dump('report/numbers.json', {'run_id': path.name, **result})
    headings = {'all': 'Все', 'one_reference_call': 'Один эталонный вызов',
                'multiple_reference_calls': 'Несколько эталонных вызовов',
                'read_only': 'Чтение', 'changes_state': 'Явное изменение состояния'}
    lines = ['# Таблицы ЛР4', '', 'Серия: ' + path.name, '',
             '## 4.2. Основная серия', '', '| Группа | ReAct | Plan |', '|---|---:|---:|']
    for group, label in headings.items():
        cells = []
        for mode in ['react', 'plan']:
            s = result['modes'][mode][group]
            cells.append(f'{s["n_success"]}/{s["n"]} ({s["success_rate"]*100:.1f}%)' if s['n'] else 'Нет задач')
        lines.append('| ' + ' | '.join([label] + cells) + ' |')
    p = result['paired']
    lines += ['', f'Оба решили: {p["both_success"]}; только ReAct: {p["react_only"]}; '
              f'только plan: {p["plan_only"]}; оба не решили: {p["both_failed"]}. '
              f'Δ(plan−ReAct) = {p["delta"]*100:+.1f} п.п.', '',
              '| Режим и исход | Вызовы модели | Инструменты | Вход, токены | Выход, токены | Время, с |',
              '|---|---:|---:|---:|---:|---:|']
    def value(s):
        return '—' if s is None else f'{s["median"]:.1f} ({s["min"]:.1f}–{s["max"]:.1f})'
    for mode in ['react', 'plan']:
        for group, label in [('all', 'все'), ('successful', 'успех'), ('unsuccessful', 'неуспех')]:
            s = result['modes'][mode]['all'][group]
            lines.append('| ' + ' | '.join([mode + ', ' + label] + [value(s[k]) for k in
                          ['model_calls', 'tool_calls', 'input_tokens', 'output_tokens', 'time_s']]) + ' |')
    lines += ['', 'Ячейки затрат: медиана (минимум–максимум).', '']
    for mode in ['react', 'plan']:
        lines.append(mode + ': причины неудач — ' + json.dumps(result['modes'][mode]['all']['failures'], ensure_ascii=False))
    Path('report/TABLES.md').write_text('\n'.join(lines), encoding='utf-8', newline='\n')
    print('report/numbers.json and report/TABLES.md written from 60 actual records')


if __name__ == '__main__':
    main()
