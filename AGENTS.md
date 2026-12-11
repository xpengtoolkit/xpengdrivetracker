# Agent notes — xpengdrivetracker

Home Assistant integration `custom_components/xpeng_drive_tracker` plus its bundled
Lovelace card (`src/`, built into `custom_components/xpeng_drive_tracker/frontend/`).
Forked from `johnbr/ha-tesla-drive-tracker` (MIT); the Tesla navigation features
were dropped because XPENG exposes none.

Read the README for what it does. This file is only what a session needs before
editing.

## Layout

| Path | What lives there |
|---|---|
| `custom_components/xpeng_drive_tracker/engine.py` | Trip engine. HA-free, so it is replayed in tests. |
| `sources.py` / `resolver.py` | Roles → entities. XPENG unique_ids are `xpeng_<VIN>_<suffix>`; GPSLogger is a chosen tracker. |
| `coordinator.py` | Picks values, chooses the phone-vs-car fix, runs the engine, saves state. |
| `view.py` | The one object entities and the websocket publish. |
| `src/` | Card sources; `markers.ts` holds the six XPENG silhouettes, `paint.ts` the colour names. |
| `tests/` | `test_*.py` are HA-free unit tests (`tests/conftest.py` aliases the package); `tests/integration/` uses `pytest-homeassistant-custom-component`. |
| `scripts/make_icon.py` | Regenerates `brand/icon*.png`; needs Pillow. |

## Commands

```bash
# Python: use a LOCAL venv, never one on the SMB mount
uv venv /tmp/xpeng-venv --python 3.13
uv pip install --python /tmp/xpeng-venv/bin/python -r requirements_test.txt
/tmp/xpeng-venv/bin/python -m pytest tests -q

# Python lint (CI pins 0.16.9 and runs it over the whole repo)
uvx ruff@0.16.9 check . --ignore EXE002   # EXE002 only fires on the SMB mount

# Card: node_modules/.bin is not executable on the SMB mount, call node directly
node node_modules/typescript/bin/tsc --noEmit
TZ=UTC node --test tests/js/*.test.ts
node node_modules/rollup/dist/bin/rollup -c
```

The committed bundle must match `src/`: CI rebuilds and diffs it. Rebuild after any
card change.

## Gotchas

- `probatio` (used by upstream) is not importable on current cores; schemas use
  `voluptuous`. Do not reintroduce `probatio`.
- The three drive events are fired on the HA bus as `xpeng_drive_tracker_<type>`;
  the coordinator's in-process listeners are only for tests.
- Speed/gear/mode go stale after 300 s (the car's drive block freezes), but the
  position and the battery do not. The tracker's `speed` attribute must keep the
  same limit as the speed sensor.
- GPSLogger attributes are `speed` (m/s) and `direction`; there is no `course`.
  Its fix is preferred only while driving, and older than 120 s it loses to the car.
- `zone.home` is a radius, not a route: `arriving` is 1.5 km from the centre, and
  `arrived` fires on entering a zone the trip did not start in.
- Never commit drive data: recordings (`*.jsonl.gz`) are gitignored, and tests and
  fixtures must use invented coordinates and VINs.

## Publishing

Always `xpengtoolkit`, never a personal account. Check `git config user.name`,
`gh auth status`, and that the remote push authenticates as `xpengtoolkit` before
pushing. On this machine the SSH key is the personal account, so pushes use
`https://xpengtoolkit:<token>@github.com/...` from `gh auth token` and are not
stored in the remote.
