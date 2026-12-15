# Answers other projects published

What other Hikvision projects put in their tests, fed to this library's parsers and
services by `tests/upstream/`. Each folder is one project: its `LICENSE` (MIT, the
project's own file), and a README naming the project, the commit the files come from, and
what was changed.

These are not captures of this project: `tests/fakes/fixtures` holds those.

hikvision_next publishes its fixtures without a license: they are never copied here.
`tests/upstream/test_hikvision_next.py` reads them from a clone of it at test time, and is
skipped without one.
