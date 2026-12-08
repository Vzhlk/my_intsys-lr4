"""Generate a reviewable Colab/Kaggle notebook; no benchmark calls during generation."""
import json
from pathlib import Path


def md(s):
    return {'cell_type': 'markdown', 'metadata': {}, 'source': s.splitlines(keepends=True)}


def code(s):
    return {'cell_type': 'code', 'metadata': {}, 'execution_count': None, 'outputs': [],
            'source': s.splitlines(keepends=True)}


cells = [
md('''# ЛР4: ReAct и plan-then-execute на GPU

Митина В.Р., 8ВМ63. Код и данные проекта: https://github.com/Vzhlk/my_intsys-lr4

**Работа уже выполнена:** основная серия `20261208-013421-exp_main-db45a2`, 60 эпизодов, ReAct 13/30, план 6/30; 23 мин 38 с на T4. Отчёт и данные доступны в репозитории без запуска GPU. Ячейки ниже нужны только для нового исследования; не запускайте все повторно ради просмотра готовых результатов. Исходный экспериментальный commit — `924668c`.

**Сначала:** в Colab выберите «Среда выполнения → Сменить среду выполнения → T4 GPU». В Kaggle выберите GPU T4/P100 и включите Internet. Платные тарифы/ресурсы для этого ноутбука автоматически не подключаются. Проверка доступности бесплатного GPU зависит от аккаунта.

Этот ноутбук выполняет код собственного агента, а не готовый агентный фреймворк. Веса Qwen Q4_K_M и llama.cpp закреплены по ревизии и хешу. Настройка/компиляция может занять 30–60 минут, прогоны — предварительно 1–3 часа; фактическое время уточняется по отладке.

**Порядок:** подготовка → проверки без модели → проба tool calling → отладка только на 10 задачах → разбор отладки и фиксация прогноза → отдельная основная серия на 30 задачах. Не запускайте итоговые задачи ради настройки промптов.
'''),
code('''import os, sys, subprocess, pathlib, shutil, json
BASE = pathlib.Path('/kaggle/working' if pathlib.Path('/kaggle/working').exists() else '/content')
ROOT = BASE / 'intsys-lr4'
RUNTIME = BASE / 'intsys-lr4-runtime'
subprocess.run(['nvidia-smi'], check=True)
if not ROOT.exists():
    subprocess.run(['git', 'clone', 'https://github.com/Vzhlk/my_intsys-lr4.git', str(ROOT)], check=True)
os.chdir(ROOT)
RUNTIME.mkdir(exist_ok=True)
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'virtualenv'], check=True)
PY = RUNTIME / 'venv/bin/python'
if not PY.exists():
    subprocess.run([sys.executable, '-m', 'virtualenv', str(RUNTIME / 'venv')], check=True)
subprocess.run([str(PY), '-m', 'pip', 'install', '-r', 'requirements.txt'], check=True)
subprocess.run(['git', 'config', 'user.name', 'Viktoria Mitina'], check=True)
subprocess.run(['git', 'config', 'user.email', '154550019+Vzhlk@users.noreply.github.com'], check=True)
def run(*args):
    command = [str(PY), '-u', *args]
    print('RUN:', ' '.join(command), flush=True)
    proc = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    for line in proc.stdout:
        print(line, end='', flush=True)
    if proc.wait():
        raise subprocess.CalledProcessError(proc.returncode, command)
print('Project ready:', ROOT)
'''),
md('''## Необязательная резервная копия на Google Drive

Без Drive результаты остаются на диске среды выполнения. Обычный разрыв браузерного соединения не равен удалению среды, но сброс/удаление runtime может стереть её диск. Поэтому скачивайте архив либо включите резервирование. Следующая ячейка требует вашего входа и разрешения Google Drive; она **не обязательна** для вычислений. Никаких паролей/ключей в код не вставляйте.

В Kaggle можно оставить результаты в `/kaggle/working` и сохранить версию ноутбука с Outputs. Запуски с результатами не публикуются из Colab автоматически.
'''),
code('''USE_GOOGLE_DRIVE = False  # поменяйте на True, если хотите дать доступ к своему Drive
if USE_GOOGLE_DRIVE:
    from google.colab import drive
    drive.mount('/content/drive')
    BACKUP = pathlib.Path('/content/drive/MyDrive/intsys-lr4-backup')
    BACKUP.mkdir(parents=True, exist_ok=True)
    os.environ['LR4_BACKUP_DIR'] = str(BACKUP)
    for folder in ['runs', 'runs_debug']:
        if (BACKUP / folder).exists():
            shutil.copytree(BACKUP / folder, ROOT / folder, dirs_exist_ok=True)
    print('Completed episode checkpoints:', BACKUP)
else:
    print('Local runtime storage only. Download the archive before deleting/resetting the runtime.')
'''),
md('''## Проверки подключения стенда и запуск модели

Проверки не используют ответы модели. Сценарный диагностический агент знает эталонные действия только для проверки стенда; его результат 36/40 нельзя выдавать за качество нашего агента.
'''),
code('''run('-m', 'pytest', 'tests/', '-q')
run('prepare_data.py')
run('scripts/check_stand.py')
run('scripts/prepare_gpu.py', '--prebuilt')  # официальный релиз с проверкой SHA-256
run('scripts/preflight.py')
'''),
md('''## 4.1. Отладка

Сначала два отладочных задания в обоих режимах. Система записывает полный трейс каждого запроса и результата инструмента. На этом этапе допустимы исправления промптов и обвязки. Итоговые 30 задач не используются.
'''),
code('''run('scripts/run_exp.py', '--debug', '--limit', '2')
'''),
md('''### Полный отладочный проход — 20 эпизодов

Продолжайте после проверки первых трейсов. Не нажимайте эту ячейку повторно без необходимости: для прерванной серии используйте resume ниже.
'''),
code('''run('scripts/run_exp.py', '--debug')
'''),
md('''### Сохранить отладку и передать для анализа

После отладки скачайте архив и передайте его в чат. По реальным трейсами будут проверены ошибки аргументов, лимиты, формат tool calling, стоимость режимов и зафиксирован прогноз. Только после этого допустима основная серия. Если нужно изменить промпт, его проверяют новым отладочным прогоном, не на итоговых задачах.
'''),
code('''run('scripts/pack_artifacts.py')
try:
    from google.colab import files
    files.download(str(ROOT / 'lr4_artifacts.zip'))
except ImportError:
    print('Download from Kaggle Output:', ROOT / 'lr4_artifacts.zip')
'''),
md('''## 4.2. Основная серия — только после фиксации отладки и прогноза

Эта ячейка специально блокируется без `frozen.json` и `hypothesis.md`. Файлы должны соответствовать реально просмотренной отладке. Промпты/обвязка на итоговых задачах не меняются.

После анализа в чате получите зафиксированную версию проекта. При смене среды сначала повторите setup сервера. Не удаляйте готовые записи ради нового результата.
'''),
code('''assert (ROOT / 'frozen.json').exists(), 'Сначала разбор отладки и фиксация прогноза'
assert (ROOT / 'hypothesis.md').exists()
run('scripts/run_exp.py')  # 60 эпизодов; ReAct/plan чередуются от задачи к задаче
run('scripts/pack_artifacts.py', '--output', 'lr4_final_artifacts.zip')
'''),
md('''## Продолжить прерванную серию

Выберите точный каталог запуска. Настройки и задачи сверяются с метаданными. Уже сохранённые результаты пропускаются, даже если они были неуспешными. Если runtime был удалён, сначала восстановите каталоги из скачанного архива или Drive.
'''),
code('''RESUME_RUN = ''  # например runs/20261207-...-exp_main-...
RESUME_IS_DEBUG = False
if RESUME_RUN:
    cmd = ['scripts/run_exp.py', '--resume', RESUME_RUN]
    if RESUME_IS_DEBUG:
        cmd += ['--debug']
    run(*cmd)
'''),
md('''## Передать итоговые результаты в чат

Архив включает сырые результаты, полные трейсы, метаданные, паспорта и снимок MLflow; модель и виртуальное окружение не включаются. На их основе собираются таблицы отчёта, четыре разбора, ответы к защите и итоговая публикация. Пока основная серия не завершена, отчёт с числовыми результатами не считается готовым.
'''),
code('''run('scripts/pack_artifacts.py')
try:
    from google.colab import files
    files.download(str(ROOT / 'lr4_artifacts.zip'))
except ImportError:
    print(ROOT / 'lr4_artifacts.zip')
''')]

ROOT = Path(__file__).resolve().parents[1]
out = ROOT / 'notebooks/LR4_GPU.ipynb'
out.write_text(json.dumps({'nbformat': 4, 'nbformat_minor': 5,
    'metadata': {'kernelspec': {'name': 'python3', 'display_name': 'Python 3'},
                 'language_info': {'name': 'python'}, 'accelerator': 'GPU',
                 'colab': {'provenance': []}}, 'cells': cells}, ensure_ascii=False, indent=1), encoding='utf-8')
print(out)
