# Contributing to salute-c2c-spec

Use Python 3.13 or later and [uv](https://docs.astral.sh/uv/). Install all
optional dependencies before running the checks from the repository root.

```bash
uv sync --locked --all-extras
uv run --locked --all-extras python tools/codegen.py --check
uv run --locked --all-extras ruff check .
uv run --locked --all-extras ruff format --check .
uv run --locked --all-extras mypy
uv run --locked --all-extras coverage run -m pytest -q
uv run --locked --all-extras coverage report
package="$(mktemp -d)"
git archive HEAD src/salute_c2c_spec schemas/sber_full_spec.json pyproject.toml README.md LICENSE LICENSE.bridge LEGAL.md | tar -x -C "$package"
uv build "$package" --out-dir "$PWD/dist"
uvx twine check --strict dist/*
```

The build commands package the committed files. Include `uv.lock` with
dependency changes. Use synthetic data for tests.

## Update the catalogue

Run the collector from a checkout. It reads the documentation index and
article pages, using page hashes to skip unchanged documents. Pass `--full`
to fetch every article. Review the changes before committing the snapshot.

```bash
before="$(mktemp)"
cp schemas/sber_full_spec.json "$before"
uv run --locked python tools/fetch_sber_schemas.py
uv run --locked python tools/diff_spec.py "$before" schemas/sber_full_spec.json
```

The comparison returns exit code 1 when it finds differences. Check the
reported fields against the source documentation, then regenerate the tables
and run the checks above. Commit the updated snapshots, hashes and tables
together. The offline check works without fetching documentation.

```bash
uv run --locked python tools/codegen.py
uv run --locked python tools/codegen.py --check
```

## Submit a change

Explain the change in your pull request, include regression tests and update
the README and changelog for user-facing changes. For breaking changes, describe
how existing users can migrate. Submit only code you can share under the
[project license](LEGAL.md).

Remove account data, credentials, device addresses and signed URLs from
examples and logs. Report vulnerabilities [privately](SECURITY.md).
