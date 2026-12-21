# salute-c2c-spec

Справочник, генерация таблиц и проверка сообщений протокола Салют C2C. Пользователи библиотеки — salute-mapper, MQTT-SberGate и salute-mqtt-client.

Сборка по зафиксированному снимку работает без сети. Справочник доступен без Pydantic.

Проект 4 из 7 в плане выделения библиотек. Пока подготовлены структура пакета
`salute_c2c_spec`, проверка установки и предложение OpenSpec. Реализация запланирована.

## План работ

- [Цель и границы](openspec/changes/extract-c2c-contract/proposal.md)
- [Устройство библиотеки и переход](openspec/changes/extract-c2c-contract/design.md)
- [Требования и сценарии](openspec/changes/extract-c2c-contract/specs/)
- [Задачи и критерии завершения](openspec/changes/extract-c2c-contract/tasks.md)

## Локальная проверка

Для разработки используем Python 3.13 и uv. Нижняя граница Python 3.13
запланирована для совместимости с потребителями. Для OpenSpec нужны Node.js
и npm. Запускайте команды из корня проекта.

```bash
uv sync --locked --python 3.13
uv run --locked pytest
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
./scripts/openspec.sh status --change extract-c2c-contract
./scripts/openspec.sh validate --all --strict
```

Во время работы отмечайте в `tasks.md` только проверенные задачи. После
переноса и проверки совместимости архивируйте изменение через OpenSpec.
