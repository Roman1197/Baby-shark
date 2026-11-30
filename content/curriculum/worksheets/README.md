# Translation worksheets

One file per language and week: `<locale>/week_NN.json`, for Hebrew (`he`), Russian (`ru`) and Spanish (`es`), weeks 5–52.

In each file, every field has `"en"` (the English, do not edit) and `"translation"` (fill this in).

- Keep list lengths and order: one translation per English step or material.
- Keep numbers, durations and week numbers.
- Tummy-time exercises: copy the sentence in `must_include_in_what_to_watch_for` word for word.
- Weeks already translated (Hebrew and Russian 5–12) are filled in; review and correct them if needed.

When you're done, run:

    python tools/i18n/worksheets.py collect

It writes each finished week into `content/curriculum/i18n/` and checks it. Weeks with empty fields are listed and skipped.

Each week needs review by a native speaker and a qualified specialist before parents see it.
