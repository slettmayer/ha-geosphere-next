"""Tests for config-entry setup in `__init__.py`."""

from __future__ import annotations

import asyncio

import pytest
from freezegun import freeze_time
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import CoreState, HomeAssistant
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

import custom_components.geosphere_next as geosphere_next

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
