"""Recording what the card is sent."""
from __future__ import annotations

import gzip
import json
from datetime import date
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.xpeng_drive_tracker.const import (
    CONF_RECORD_DAYS,
    CONF_RECORD_DRIVES,
    DOMAIN,
)
from custom_components.xpeng_drive_tracker.recording import expired

from .conftest import Car


def folder(hass: HomeAssistant, car: Car) -> Path:
    return Path(hass.config.path(DOMAIN, "recordings", car.entry.entry_id))


def recorded(hass: HomeAssistant, car: Car) -> list[dict[str, Any]]:
    lines = []
    for path in sorted(folder(hass, car).glob("*.jsonl.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as file:
            lines += [json.loads(line) for line in file]
    return lines


async def start_recording(
    hass: HomeAssistant, car: Car, tmp_path: Path, days: int = 7
) -> None:
    hass.config.config_dir = str(tmp_path)
    hass.config_entries.async_update_entry(
        car.entry, options={CONF_RECORD_DRIVES: True, CONF_RECORD_DAYS: days}
    )
    await car.start()


def test_expired_keeps_the_days_asked_for() -> None:
    names = [
        "2026-01-01.jsonl.gz",
        "2026-01-08.jsonl.gz",
        "2026-01-10.jsonl.gz",
        "notes.txt",
        "2026-01-01.jsonl",
    ]
    assert expired(names, date(2026, 1, 15), 7) == [
        "2026-01-01.jsonl.gz",
        "2026-01-08.jsonl.gz",
    ]


async def test_nothing_is_recorded_by_default(
    car: Car, hass: HomeAssistant, tmp_path: Path
) -> None:
    hass.config.config_dir = str(tmp_path)
    await car.start()
    await car.report("speed", "40")
    await car.stop()
    assert not (tmp_path / DOMAIN).exists()


async def test_a_snapshot_then_deltas_are_written_when_enabled(
    car: Car, hass: HomeAssistant, tmp_path: Path
) -> None:
    await start_recording(hass, car, tmp_path)
    await car.report("gear", "D")
    await car.stop()

    lines = recorded(hass, car)
    assert [line["type"] for line in lines] == ["snapshot", "delta"]
    assert lines[0]["state"] == "parked"
    assert lines[1]["state"] == "driving"
    assert lines[1]["driving"] is True
    assert "battery" not in lines[1]
    assert lines[1]["t"] == dt_util.utcnow().timestamp()


async def test_old_recordings_are_deleted(
    car: Car, hass: HomeAssistant, tmp_path: Path
) -> None:
    today = dt_util.now().date()
    hass.config.config_dir = str(tmp_path)
    old = folder(hass, car)
    old.mkdir(parents=True)
    names = ("2025-12-01.jsonl.gz", f"{today.isoformat()}.jsonl.gz", "notes.txt")
    for name in names:
        (old / name).write_bytes(b"")

    await start_recording(hass, car, tmp_path, days=3)
    await car.stop()

    assert sorted(path.name for path in old.iterdir()) == [
        f"{today.isoformat()}.jsonl.gz",
        "notes.txt",
    ]


async def test_turning_recording_off_still_deletes_old_ones(
    car: Car, hass: HomeAssistant, tmp_path: Path
) -> None:
    hass.config.config_dir = str(tmp_path)
    old = folder(hass, car)
    old.mkdir(parents=True)
    (old / "2025-12-01.jsonl.gz").write_bytes(b"")
    await car.start()
    await car.stop()
    assert list(old.iterdir()) == []


async def test_removing_the_car_deletes_its_recordings(
    car: Car, hass: HomeAssistant, tmp_path: Path
) -> None:
    await start_recording(hass, car, tmp_path)
    await car.report("speed", "40")
    await car.stop()
    assert folder(hass, car).exists()

    await hass.config_entries.async_remove(car.entry.entry_id)
    await hass.async_block_till_done()
    assert not folder(hass, car).exists()
