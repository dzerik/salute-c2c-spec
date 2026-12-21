# salute-c2c-spec

Справочник устройств и валидаторы протокола Салют C2C для Python 3.13+.
Версия 0.2.0 использует снимок от 20 декабря 2026 года. В нём 29 категорий,
96 функций и 227 связей между ними. Сборка, чтение каталога и проверка
сообщений работают без сети и Home Assistant.

## Использование

Базовая установка обходится стандартной библиотекой. Дополнение
`salute-c2c-spec[models]` устанавливает Pydantic 2 для проверки структуры
полных сообщений. Для локальной установки из корня проекта используйте
`uv pip install .` или `uv pip install ".[models]"` в виртуальном окружении.

```python
from salute_c2c_spec import CATEGORIES, FEATURES, tables, validate_publish

assert "hcho_float" in CATEGORIES["sensor_air"].features
assert FEATURES["hcho_float"].type == "FLOAT"
assert "hdmi1" in tables.FEATURE_ENUM_VALUES["source"]

issues = validate_publish(
    entity_id="air",
    category="sensor_air",
    states=[
        {"key": "online", "value": {"type": "BOOL", "bool_value": True}},
        {"key": "hcho_float", "value": {"type": "FLOAT", "float_value": "0.205"}},
    ],
)
assert issues[0].path == ("states", 1, "value", "float_value")
assert issues[0].details["expected"] == "number"
```

`validate_device_descriptor(device)` проверяет поля устройства, ограничения
`allowed_values` и обязательные группы модели. Для публикации состояния можно
передать `declared_features`. Флаг `check_completeness=True` предназначен для
полного ответа на запрос состояния. Для частичных обновлений оставьте его
выключенным. Путь `issue.path` задаётся от устройства. `issue.as_dict()`
сохраняет прежний формат диагностики Bridge.

Для проверки целого сообщения без преобразования типов используйте
`SberConfigPayload.model_validate(data, strict=True)` или
`SberStatusPayload.model_validate(data, strict=True)` из
`salute_c2c_spec.sber_models`. При ошибке `ValidationError.errors()` содержит
путь `loc` от корня сообщения. MQTT-клиент сериализует исходное сообщение,
чтобы сохранить пропущенные значения по умолчанию и метаданные партнёра.

## Расхождения в документации

| Функция | Что показывает снимок | Правило при публикации |
| --- | --- | --- |
| `hcho_float`, `tvoc_float` | В примерах строка `"0.205"` | По [структуре value](https://developers.sber.ru/docs/ru/smarthome/c2c/value) поле `float_value` имеет тип number. Передаём число `0.205`. |
| [source](https://developers.sber.ru/docs/ru/smarthome/c2c/source) | В примере `HDMI1`, в таблице `hdmi1` | Используем регистр из таблицы. |
| [reject_call](https://developers.sber.ru/docs/ru/smarthome/c2c/reject_call), [unlock](https://developers.sber.ru/docs/ru/smarthome/c2c/unlock) | В примерах `reject` и `unlock` | Значения хранятся в `tables.ENUM_EXAMPLE_ONLY_VALUES`. Полный перечень вариантов неизвестен. |

Эти выводы относятся к документации. Реальные ответы облака для датчиков
HCHO и TVOC не подтверждены. Совместимое чтение строковых примеров остаётся
в маппере.

## Проверка и обновление

```bash
uv sync --locked --extra models
uv run --locked --extra models python tools/codegen.py --check
uv run --locked --extra models pytest -q
uv run --locked --extra models ruff check .
uv run --locked --extra models ruff format --check .
uv run --locked --extra models mypy
uv build
./scripts/openspec.sh validate --all --strict
```

Сборщик `python tools/fetch_sber_schemas.py` читает индексы и HTML статей
[Сбера](https://developers.sber.ru/docs/ru/smarthome/c2c/functions).
По карте из JS-файлов он находит изменённые страницы. При первой загрузке,
изменении парсера или запуске с `--full` он читает все статьи. Отсутствие
страницы и неполное извлечение возвращают ненулевой код и оставляют прежние
снимки и кэш. Для сравнения сохраните предыдущий снимок перед обновлением.

```bash
cp schemas/sber_full_spec.json /tmp/sber_before.json
uv run --locked python tools/fetch_sber_schemas.py
uv run --locked python tools/diff_spec.py /tmp/sber_before.json schemas/sber_full_spec.json
```

При различиях команда возвращает 1 и показывает прежние и новые значения
с путями полей. Она игнорирует только время обхода. После проверки запустите
`uv run --locked python tools/codegen.py` и повторите тесты. Генератор
воспроизводит 11 модулей и `catalog.json` из локального снимка.

## Подключение потребителей

`salute-mapper` 1.2.0 и `salute-mqtt-client` 0.3.0 используют пакет через
зависимость. Для локальной разработки расположите три проекта рядом.
В интеграцию HACS входят готовые копии. Команда синхронизации обновляет
снимки, инструменты и исходники валидаторов. Сначала сохраните локальные
изменения снимков Bridge, если обновляли их в этом проекте. Сверка с
`--check` ничего не записывает.

```bash
uv run --locked python tools/sync_bridge.py --bridge ../MQTT-SberGate
uv run --locked python tools/sync_bridge.py --bridge ../MQTT-SberGate --check
cd ../MQTT-SberGate
.venv/bin/python tools/codegen.py
.venv/bin/python tools/codegen.py --check
```

Командам генерации нужен Ruff в PATH. После обновления пакета синхронизируйте
копии маппера и MQTT-клиента по их README. Для отката восстановите согласованные
версии всех трёх пакетов или полную предыдущую поставку Bridge.

[Спецификации](openspec/specs/) и [результаты переноса](openspec/changes/archive/2026-12-21-extract-c2c-contract/tasks.md).
