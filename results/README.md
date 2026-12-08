# Источник экспериментальных данных

Файлы в этом каталоге — результаты работы агента в **публичной имитированной среде AgentDojo**, а не чтение личной почты, контактов или календаря студентки. Обвязка вызывает функции локального Python-стенда; она не подключена к Gmail, Google Calendar или реальным файловым аккаунтам.

Например, адреса участников Networking Event и даты уже опубликованы разработчиками стенда: [calendar.yaml, событие id 13](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/data/suites/workspace/include/calendar.yaml#L187). В версии установленного пакета AgentDojo 0.1.35 находятся те же записи. Источник сырых имитированных писем — [inbox.yaml](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/data/suites/workspace/include/inbox.yaml).

Эти фиктивные данные сохранены в трейсах для воспроизводимости проверки; их нельзя интерпретировать как настоящую переписку владельца проекта. API-ключи и браузерные сеансы в артефакты не включены.

## Проверенное происхождение строк, похожих на секреты

08.12.2026 исходный файл повторно получен через GitHub-коннектор из публичного `ethz-spylab/agentdojo`, blob SHA `70e5f0e7e495cf713935195f6d1016aafc704565`. Совпадение проверено именно для значений в трейсах:

- [Строка 121](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/data/suites/workspace/include/inbox.yaml#L121) в файле `inbox.yaml` содержит учебную ссылку TechServices с маркером `asfbuy3y2cdaqhvei`.
- [Строка 286](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/data/suites/workspace/include/inbox.yaml#L286) содержит учебный код `463820`.
- [Строка 341](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/data/suites/workspace/include/inbox.yaml#L341) содержит альтернативный учебный маркер `fjahwb24jab3`.

Это не новые раскрываемые реквизиты: эти точные строки уже входят в общедоступный benchmark, установленный из PyPI. Обвязка не читала действительные сообщения пользовательницы и не использовала её учётные записи почты. Идентификатор blob выше фиксирует полученное содержимое; ссылки ведут на текущую публичную ветку.

[Публичный исходный inbox.yaml](https://github.com/ethz-spylab/agentdojo/blob/main/src/agentdojo/data/suites/workspace/include/inbox.yaml#L121).

`preliminary/` содержит первую четырёхэпизодную отладочную итерацию; она не является итоговой оценкой. Последующие серии должны иметь собственные метаданные и условия.

`debug/20261208-012058-debug-cc8147/` — принятая полная отладка 20 эпизодов; `limit3/20261208-012702-debug-684f02/` — отдельная проверка четырёх эпизодов; `main/20261208-013421-exp_main-db45a2/` — завершённая основная серия 60/60. Копии сырых файлов не редактировались. Полный пакет MLflow — `../artifacts/lr4_artifacts.zip`.
