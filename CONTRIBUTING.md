# Contributing to Owlview

Small, focused changes are the easiest to review.

- **Bugs:** say what you did, what happened and what you expected. Attach the picture or archive if you can share it.
- **Translations:** edit `owlview_app/locales/<lang>.json`. Keep every key that `ko.json` has; `python owlview_main.py --selftest`
  checks this. A new language needs an entry in `owlview_app/i18n.py` (`LANGS`).
- **Code:** open an issue first for larger changes.

## Development

```
python -m pip install -r requirements.txt
python owlview_main.py                       # run
python -m unittest tests/test_window.py      # one test file; run each file on its own
python owlview_main.py --selftest
```

- Python 3.14, PySide6. Reading files: `owlview_app/source.py` and `decode.py`. Reading ahead: `loader.py`. Main window: `ui/window.py`.
- Keep the UI calm: one accent color, thin lines, no decorative effects.
- New behaviour should come with a test in `tests/`.

By contributing you agree that your contribution is licensed under GPL-3.0-or-later.
Questions: wind2sp@9rowpar.com
