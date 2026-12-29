"""Tests for config-entry setup in `__init__.py`."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import patch

import pytest
from freezegun import freeze_time
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers.storage import Store
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

import custom_components.geosphere_next as geosphere_next
from custom_components.geosphere_next.const import DOMAIN
from custom_components.geosphere_next.models import ForecastData

from .conftest import (
    AROME_URL,
    ENSEMBLE_URL,
    INCA_URL,
    NOWCAST_URL,
    load_fixture,
    mock_response,
)

FROZEN_NOW = "2026-07-15T16:00:00+00:00"
DEADLINE = 0.05

# The `freezer` fixture stops the monotonic clock as well, and with it every
# event-loop timer; these tests need `asyncio.timeout` and `asyncio.sleep` to
# fire, so they pin the date with a clock that keeps ticking.


@pytest.fixture
def short_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(geosphere_next, "STARTUP_SETUP_TIMEOUT", DEADLINE)


def _mock_api(aioclient_mock: AiohttpClientMocker, arome_side_effect) -> None:
    aioclient_mock.get(AROME_URL, side_effect=arome_side_effect)
    aioclient_mock.get(ENSEMBLE_URL, json=load_fixture("ensemble.json"))
    aioclient_mock.get(NOWCAST_URL, json=load_fixture("nowcast.json"))
    aioclient_mock.get(INCA_URL, json=load_fixture("inca.json"))


async def test_hanging_api_during_startup_defers_setup(
    hass: HomeAssistant,
    mock_config_entry,
    aioclient_mock: AiohttpClientMocker,
    short_deadline: None,
) -> None:
    """While HA starts, a hanging request must not hold up the bootstrap.

    Setup gives up at the startup deadline and lands in `SETUP_RETRY`, which
    HA retries once it is running instead of waiting on it.
    """

    async def hang(method, url, data):
        await asyncio.Event().wait()

    _mock_api(aioclient_mock, hang)
    hass.set_state(CoreState.starting)
    mock_config_entry.add_to_hass(hass)

    async with asyncio.timeout(5):
        assert not await hass.config_entries.async_setup(mock_config_entry.entry_id)

    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_slow_api_after_startup_is_waited_for(
    hass: HomeAssistant,
    mock_config_entry,
    aioclient_mock: AiohttpClientMocker,
    short_deadline: None,
) -> None:
    """Once HA is running, the startup deadline no longer applies.

    The retry after startup must be able to finish against an API that is
    slow but working, or the entry would stay in `SETUP_RETRY` for good.
    """

    async def slow(method, url, data):
        await asyncio.sleep(DEADLINE * 4)
        return mock_response(json=load_fixture("arome.json"))

    _mock_api(aioclient_mock, slow)
    await hass.config.async_set_time_zone("Europe/Vienna")
    mock_config_entry.add_to_hass(hass)

    with freeze_time(FROZEN_NOW, tick=True):
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.LOADED


def _mock_outage(aioclient_mock: AiohttpClientMocker) -> None:
    """Replace every mocked dataset with a 503."""
    aioclient_mock.clear_requests()
    for url in (AROME_URL, ENSEMBLE_URL, NOWCAST_URL, INCA_URL):
        aioclient_mock.get(url, status=503)


async def _setup_then_unload(hass: HomeAssistant, entry) -> ForecastData:
    """Load the entry once against a working API, then unload it.

    Setting it up again afterwards builds new coordinators, as a restart does,
    so only what was stored on disk is left of the first run.
    """
    await hass.config.async_set_time_zone("Europe/Vienna")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    data = entry.runtime_data.forecast.data
    assert await hass.config_entries.async_unload(entry.entry_id)
    return data


async def test_restart_during_an_outage_serves_the_stored_runs(
    hass: HomeAssistant,
    mock_config_entry,
    mock_api: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The last model runs survive a restart, so an outage does not blank them."""
    freezer.move_to(FROZEN_NOW)
    before = await _setup_then_unload(hass, mock_config_entry)

    _mock_outage(mock_api)
    freezer.move_to("2026-07-15T17:00:00+00:00")
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    after = mock_config_entry.runtime_data.forecast.data
    assert after.reference_time == before.reference_time
    assert after.ensemble_reference_time == before.ensemble_reference_time
    # Every row still ahead is identical, ensemble values included.
    assert after.hourly == before.hourly[1:]
    assert hass.states.get("weather.geosphere_next").state != STATE_UNAVAILABLE


async def test_stored_run_past_the_age_bound_is_not_served(
    hass: HomeAssistant,
    mock_config_entry,
    mock_api: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A stored run gets the same 12 h bound as one held in memory."""
    freezer.move_to(FROZEN_NOW)
    await _setup_then_unload(hass, mock_config_entry)

    _mock_outage(mock_api)
    freezer.move_to("2026-07-16T00:00:00+00:00")
    assert not await hass.config_entries.async_setup(mock_config_entry.entry_id)

    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_runs_are_stored_only_when_one_changes(
    hass: HomeAssistant,
    mock_config_entry,
    mock_api: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A run is polled many times but written to disk once."""
    freezer.move_to(FROZEN_NOW)
    with patch.object(Store, "async_save", autospec=True) as save:
        await _setup_then_unload(hass, mock_config_entry)
        assert save.call_count == 1

    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    coordinator = mock_config_entry.runtime_data.forecast
    newer = load_fixture("ensemble.json")
    newer["reference_time"] = "2026-07-15T15:00+00:00"
    with patch.object(Store, "async_save", autospec=True) as save:
        await coordinator.async_refresh()
        assert save.call_count == 0

        mock_api.clear_requests()
        mock_api.get(AROME_URL, json=load_fixture("arome.json"))
        mock_api.get(ENSEMBLE_URL, json=newer)
        await coordinator.async_refresh()
        assert save.call_count == 1


async def test_removing_the_entry_removes_its_stored_runs(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_config_entry,
    mock_api: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    freezer.move_to(FROZEN_NOW)
    await _setup_then_unload(hass, mock_config_entry)
    key = f"{DOMAIN}.{mock_config_entry.entry_id}"
    assert key in hass_storage

    await hass.config_entries.async_remove(mock_config_entry.entry_id)

    assert key not in hass_storage


@pytest.mark.parametrize(
    "stored",
    [
        pytest.param({"version": 1, "data": {"arome": {}}}, id="unknown layout"),
        pytest.param({"version": 99, "data": {}}, id="newer version"),
    ],
)
async def test_unreadable_stored_runs_do_not_block_setup(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_config_entry,
    mock_api: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
    stored: dict[str, Any],
) -> None:
    """The stored runs are only a fallback: without them, setup just fetches.

    The fetched runs then replace what could not be read.
    """
    freezer.move_to(FROZEN_NOW)
    key = f"{DOMAIN}.{mock_config_entry.entry_id}"
    hass_storage[key] = {"minor_version": 1, "key": key, **stored}

    await _setup_then_unload(hass, mock_config_entry)

    assert "Ignoring the stored model runs" in caplog.text
    assert hass_storage[key]["version"] == 1
    assert hass_storage[key]["data"]["arome"]["timestamps"]
