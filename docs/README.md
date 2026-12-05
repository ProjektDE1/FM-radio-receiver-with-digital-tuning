# Sphinx documentation

The API documentation of the FM radio is generated with [Sphinx](https://www.sphinx-doc.org) from the docstrings in `../src`.

| File | Purpose |
|---|---|
| `conf.py` | Sphinx settings: path to `../src`, mocked modules, theme |
| `index.rst` | title page |
| `api.rst` | documented modules and classes |
| `requirements.txt` | documentation dependencies |
| `Makefile`, `make.bat` | build shortcuts (Linux/macOS, Windows) |

## Build locally

Requirements: Python 3.9 or newer.

```bash
pip install -r requirements.txt
make html          # Windows: .\make.bat html
```

Run the commands in this `docs` folder. The result is in `_build/html/index.html`; the `_build` folder is not committed (see `.gitignore`).
