# Contributing

Start with the [project map](docs/project-map.md) and [setup guide](docs/getting-started.md). Use a separate checkout or development environment; the installed server is not a test sandbox.

## Changes

Keep changes focused. Explain the problem, the resulting behavior and how it was checked. Preserve device payloads, CSV schemas and existing URLs unless a change to those interfaces is part of the task. Keep earlier implementations and distinct dashboard variants until their removal is agreed.

Document new components and configuration in English. Use placeholders in examples and synthetic fixtures in tests. Do not include device captures, subscriber data or credentials in issues, screenshots or commits.

## Checks

```bash
python -m pip install -r requirements-test.txt
python -m pytest -q
```

For JavaScript changes, use Node >=24.15.0:

```bash
npm --prefix tests ci
npm --prefix tests test
```

Run `python tests/forecast_smoke.py` separately for forecasting changes, with the ML dependencies installed. External services must be mocked in routine regression tests.

## Issues and pull requests

For a bug, include the component, reproduction steps, expected behavior and a sanitized error. For a pull request, describe the final change, checks and any deployment requirements. Keep operational history separate from user-facing setup instructions.

A project-wide license has not yet been selected by the owner. Existing third-party notices must remain intact.
