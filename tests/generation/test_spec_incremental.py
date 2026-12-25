"""Проверки загрузки спецификации без обращений к порталу Сбера."""

from __future__ import annotations

import json

import pytest

from tools import fetch_sber_schemas as scraper


def test_manifest_matches_only_russian_c2c_articles():
    """Один и тот же слаг есть в двух локалях. Важен хеш содержимого, а не только имя."""
    main = (
        'a:[()=>r.e("51").then(r.bind(r,1)),"@site/docs/en/smarthome/c2c/light.mdx",1],'
        'b:[()=>r.e("42").then(r.bind(r,2)),"@site/docs/ru/smarthome/c2c/light.mdx",2],'
        'c:[()=>r.e("8").then(r.bind(r,3)),"@site/docs/ru/smarthome/c2c/light-brightness.mdx",3]'
    )
    runtime = 'r.u=e=>"assets/js/"+({42:"00000001",8:"00000002"}[e])+"."+{42:"12345678",8:"abcdfefa"}[e]+".js"'
    assert scraper.article_hashes(main, runtime) == {"light": "12345678", "light-brightness": "abcdfefa"}
    assert not scraper.article_hashes(main, "")


@pytest.fixture
def portal(monkeypatch, tmp_path):
    """Два индекса и версия каждой статьи. Неожиданный сетевой запрос ломает тест."""
    spec = json.loads(scraper.FULL_SPEC_FILE.read_text())
    path = tmp_path / "sber_full_spec.json"
    monkeypatch.setattr(scraper, "FULL_SPEC_FILE", path)
    monkeypatch.setattr(scraper, "SCHEMAS_FILE", tmp_path / "sber_schemas.json")
    monkeypatch.setattr(scraper, "MIN_ARTICLE_CHARS", 1)
    monkeypatch.setattr(scraper, "sync_playwright", None)
    cdn = "https://media.sberdevices.ru/bsm-docs/1/docs/assets/js"
    docs = scraper.BASE_URL
    main = f"{cdn}/main.abc.js"
    runtime = f"{cdn}/runtime~main.abc.js"
    functions = [name.replace("_", "-") if name == "light_brightness" else name for name in spec["functions"]]
    slugs = [*scraper.CATEGORIES, *functions, *(slug for _, slug in scraper.STRUCTURE_PAGES)]
    hashes = dict.fromkeys(slugs, "aaaaaaaa")
    path.write_text(json.dumps(spec))
    scraper.save_page_hashes(spec, hashes)
    requested = []

    def index(names):
        links = "".join(f'<a href="/docs/ru/smarthome/c2c/{slug}">{slug}</a>' for slug in names)
        return f'<script src="{main}"></script><script src="{runtime}"></script><article>{links}</article>'

    pages = {
        f"{docs}/devices": index(scraper.CATEGORIES),
        f"{docs}/functions": index(functions),
        main: ",".join(
            f'()=>r.e("{i}").then(r.bind(r,{i})),"@site/docs/ru/smarthome/c2c/{slug}.mdx"'
            for i, slug in enumerate(slugs)
        ),
    }

    def get(url, **kwargs):
        requested.append(url)
        if url == runtime:
            table = ",".join(f'{i}:"{hashes[slug]}"' for i, slug in enumerate(slugs) if slug in hashes)
            return scraper.FetchResult(url, 'r.u=e=>"assets/js/"+(n[e]||e)+"."+({' + table + '})[e]+".js"', 200, None)
        if url not in pages:
            return scraper.FetchResult(url, None, 404, "absent")
        return scraper.FetchResult(url, pages[url], 200, None)

    monkeypatch.setattr(scraper, "fetch_html", get)
    return spec, hashes, pages, requested


def test_reuse_and_refresh_one_function(portal):
    """Повторный обход запрашивает только индексы и карту, изменение обновляет одну функцию."""
    spec, hashes, pages, requested = portal
    assert scraper.main() == 0
    assert len(requested) == 4
    assert json.loads(scraper.FULL_SPEC_FILE.read_text()) == spec

    requested.clear()
    url = f"{scraper.BASE_URL}/light-brightness"
    hashes["light-brightness"] = "bbbbbbbb"
    pages[url] = """
    <title>Функция light_brightness</title>
    <article><h1>light_brightness (яркость)</h1><p id="date-update">Обновлено 04 апреля 2025</p>
    <p>Тип данных: INTEGER(10,1000).</p>
    <p>Способ использования: хранит состояние устройства и может менять его.</p>
    <p>Назначение: яркость с шагом в 5.</p>
    <p>Функция должна быть добавлена в описания моделей всех поддерживающих ее устройств.</p>
    <pre>{"states":[{"key":"light_brightness","value":{"type":"INTEGER","integer_value":"50"}}]}</pre>
    </article>"""
    assert scraper.main() == 0
    assert len(requested) == 5
    assert url in requested
    updated = json.loads(scraper.FULL_SPEC_FILE.read_text())
    assert updated["functions"]["light_brightness"]["range"] == "10,1000"
    requested.clear()
    assert scraper.main() == 0
    assert len(requested) == 4


@pytest.mark.parametrize("reason", ["full", "partial", "tampered", "bad_cache", "missing_bundle"])
def test_full_crawl_and_preserve_good_files_on_failure(portal, reason):
    """Неполная карта, неверный снимок или явная команда исключают повторное использование."""
    _, hashes, pages, requested = portal
    if reason == "partial":
        del hashes["light"]
    elif reason == "tampered":
        spec = json.loads(scraper.FULL_SPEC_FILE.read_text())
        del spec["functions"]["on_off"]
        scraper.FULL_SPEC_FILE.write_text(json.dumps(spec))
    elif reason == "bad_cache":
        scraper.FULL_SPEC_FILE.with_name("sber_page_hashes.json").write_text("{")
    elif reason == "missing_bundle":
        del pages[next(url for url in pages if "/main." in url)]

    original = {p: p.read_bytes() for p in scraper.FULL_SPEC_FILE.parent.iterdir()}
    assert scraper.main(full=reason == "full") == scraper.EXIT_PAGES_FAILED
    assert {f"{scraper.BASE_URL}/{slug}" for slug in ("light", "online", "model")} <= set(requested)
    assert original == {p: p.read_bytes() for p in scraper.FULL_SPEC_FILE.parent.iterdir()}


def test_enum_interval_and_step_from_text():
    """Возможны режимы и числовые имена в одном ENUM. Не путать значения с примерами."""
    text = (
        "Назначение: мощность\nauto — автоматически.\n"
        "Число в диапазоне от 1 до 10, где 1 — минимум, 10 — максимум.\n"
        "Устройства с этой функцией\nhvac_boiler — котёл."
    )
    expected = ["auto", *map(str, range(1, 11))]
    assert scraper.extract_enum_values(text) == expected
    assert list(scraper.extract_enum_descriptions(text)) == expected
    page = scraper.HttpDocPage("", "<article>Тип данных: INTEGER(0,100). Назначение: с шагом в 5%.</article>")
    assert scraper.extract_function_spec(page, "open-percentage")["step"] == 5


def test_degraded_table_is_not_cached(portal):
    """JSON-пример не подменяет исчезнувшую таблицу обязательных функций."""
    _, hashes, pages, _ = portal
    hashes["light"] = "cccccccc"
    pages[f"{scraper.BASE_URL}/light"] = (
        '<article><pre>{"category":"light","features":["online","on_off"]}</pre></article>'
    )
    before = {p: p.read_bytes() for p in scraper.FULL_SPEC_FILE.parent.iterdir()}
    assert scraper.main() != 0
    assert before == {p: p.read_bytes() for p in scraper.FULL_SPEC_FILE.parent.iterdir()}


def test_nested_allowed_values_come_from_field_descriptions():
    """Вложенные ключи берём из требований внутри ячейки, без догадок по типу."""
    spec = json.loads(scraper.FULL_SPEC_FILE.read_text())
    structures = spec["structures"]
    fields = structures["allowed_values"]["fields"]
    expected = {"integer_values": ["min", "max", "step"], "float_values": ["min", "max"], "enum_values": ["values"]}
    assert scraper.derive_protocol_facts(structures)["allowed_values_required_fields"] == expected
    fields["integer_values"]["description"] = "Обязательно указываются:\nmin. Минимум.\nmax. Максимум."
    assert scraper.derive_protocol_facts(structures)["allowed_values_required_fields"]["integer_values"] == [
        "min",
        "max",
    ]


def test_catalog_loss_is_reported_by_name(capsys):
    """Проверяем исчезновение одного элемента при прежнем числе статей."""
    previous = {
        "categories": {"light": {"conditional_any_of": [["a", "b"]]}},
        "functions": {"source": {"enum_values": ["hdmi1", "hdmi2"]}},
        "structures": {"device": {"fields": {"id": {}, "name": {}}}},
    }
    current = {
        "categories": {"light": {"conditional_any_of": []}},
        "functions": {"source": {"enum_values": ["hdmi2", "hdmi3"]}},
        "structures": {"device": {"fields": {"id": {}, "other": {}}}},
    }
    assert not scraper.report_catalog_losses(previous, current)
    report = capsys.readouterr().out
    for missing in ("conditional_any_of", "hdmi1", "name"):
        assert missing in report


def test_degraded_extraction_preserves_all_files(portal, monkeypatch):
    monkeypatch.setattr(scraper, "report_structure_coverage", lambda *args: False)
    files = scraper.FULL_SPEC_FILE.parent
    before = {p: p.read_bytes() for p in files.iterdir()}
    assert scraper.main() == scraper.EXIT_EXTRACTION_DEGRADED
    assert before == {p: p.read_bytes() for p in files.iterdir()}


def test_complete_offline_crawl_then_cached_run(tmp_path, monkeypatch):
    """Два индекса, категория, три функции и все семь структур проходят через реальный HTTP-парсер."""
    from html import escape

    original = json.loads(scraper.FULL_SPEC_FILE.read_text())
    target = tmp_path / "sber_full_spec.json"
    monkeypatch.setattr(scraper, "FULL_SPEC_FILE", target)
    monkeypatch.setattr(scraper, "SCHEMAS_FILE", tmp_path / "sber_schemas.json")
    monkeypatch.setattr(scraper, "MIN_ARTICLE_CHARS", 1)
    monkeypatch.setattr(scraper, "sync_playwright", None)
    monkeypatch.setattr(scraper, "CATEGORIES", ("curtain",))
    pages = {
        "devices": '<a href="/docs/ru/smarthome/c2c/curtain">curtain</a>',
        "functions": "".join(
            f'<a href="/docs/ru/smarthome/c2c/{name}">{name}</a>' for name in ("online", "open_set", "open_percentage")
        ),
        "open_set": (
            "<h1>open_set (открывание)</h1><p>Тип данных: ENUM.</p>"
            "<p>Способ использования: не хранит состояние устройства, может менять его.</p>"
            "<p>Назначение: движение.</p><p>open — открыть.</p><p>close — закрыть.</p>"
            "<p>При описании модели устройства перечень доступных режимов работы функции можно сократить.</p>"
            "<p>Функция должна быть добавлена в описания моделей всех поддерживающих ее устройств.</p>"
            '<pre>{"states":[{"key":"open_set","value":{"type":"ENUM","enum_value":"open"}}]}</pre>'
        ),
        "open_percentage": (
            "<h1>open_percentage (открытие)</h1><p>Тип данных: INTEGER(0,100).</p>"
            "<p>Способ использования: хранит состояние устройства и может менять его.</p>"
            "<p>Функция должна быть добавлена в описания моделей всех поддерживающих ее устройств.</p>"
            '<pre>{"states":[{"key":"open_percentage","value":{"type":"INTEGER","integer_value":"10"}}]}</pre>'
        ),
        "curtain": (
            '<h2 id="dostupnye-funktsii-ustroystva">Доступные функции устройства</h2>'
            "<p>Для устройства обязательно должен быть описан способ открытия: либо open_percentage, либо open_set, либо они оба.</p>"
            "<table><thead><tr><th>Функция</th><th>Обязательная?</th><th>Описание</th></tr></thead>"
            '<tbody><tr><td><a href="/docs/ru/smarthome/c2c/online">online</a></td>'
            "<td>✔︎</td><td>Доступность устройства</td></tr>"
            '<tr><td><a href="/docs/ru/smarthome/c2c/open_set">open_set</a></td><td>✔︎*</td><td>Команда</td></tr>'
            '<tr><td><a href="/docs/ru/smarthome/c2c/open_percentage">open_percentage</a></td><td>✔︎*</td><td>Процент</td></tr>'
            '</tbody></table><pre>{"default_name":"Штора"}</pre>'
            '<pre>{"category":"curtain","features":["online","open_set"]}</pre>'
        ),
        "online": (
            "<h1>online (доступность устройства)</h1><p>Тип данных: BOOL.</p>"
            "<p>Способ использования: хранит состояние устройства, менять его не может.</p>"
            "<p>Функция должна быть добавлена в описания моделей всех поддерживающих ее устройств.</p>"
            '<pre>{"states":[{"key":"online","value":{"type":"BOOL","bool_value":true}}]}</pre>'
        ),
    }
    for key, slug in scraper.STRUCTURE_PAGES:
        rows = []
        for field, info in original["structures"][key]["fields"].items():
            required = "✔︎*" if info["conditional"] else "✔︎" if info["obligatory"] else ""
            cells = (field, info["type"], required, info["description"])
            rows.append("<tr>" + "".join("<td>" + escape(v).replace("\n", "<br>") + "</td>" for v in cells) + "</tr>")
        pages[slug] = (
            "<table><thead><tr><th>Поле</th><th>Тип</th><th>Обязательное?</th><th>Описание</th></tr></thead>"
            "<tbody>" + "".join(rows) + "</tbody></table>"
        )
    requests = []

    def get(url, **kwargs):
        slug = url.rsplit("/", 1)[1]
        requests.append(slug)
        html = f'<title>Функция {slug}</title><article><p id="date-update">Обновлено 04 апреля 2025</p>{pages[slug]}</article>'
        return scraper.FetchResult(url, html, 200, None)

    monkeypatch.setattr(scraper, "fetch_html", get)
    hashes = dict.fromkeys(pages, "12345678")
    monkeypatch.setattr(scraper, "_read_manifest", lambda *a: (set(hashes), hashes))
    assert scraper.main(full=True) == scraper.EXIT_OK
    assert sorted(requests) == sorted(pages)
    expected = target.read_bytes()
    snapshot = json.loads(expected)
    assert snapshot["protocol"] == original["protocol"]
    assert snapshot["functions"]["online"]["used_in_categories"] == ["curtain"]
    assert snapshot["categories"]["curtain"]["obligatory"] == ["online"]
    requests.clear()
    assert scraper.main() == scraper.EXIT_OK
    assert sorted(requests) == ["devices", "functions"]
    assert target.read_bytes() == expected
