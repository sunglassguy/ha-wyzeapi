"""Tests for the Wyze token manager."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from homeassistant.exceptions import ConfigEntryAuthFailed
from wyzeapy.exceptions import AccessTokenError, LoginError
from wyzeapy.wyze_auth_lib import WyzeAuthLib

from custom_components.wyzeapi.const import (
    ACCESS_TOKEN,
    API_KEY,
    KEY_ID,
    REFRESH_TIME,
    REFRESH_TOKEN,
)
from custom_components.wyzeapi.token_manager import (
    TokenManager,
    token_exception_handler,
)


@pytest.mark.asyncio
async def test_token_callback_preserves_api_credentials() -> None:
    entry = SimpleNamespace(
        data={
            "username": "user@example.com",
            "password": "hunter2",
            KEY_ID: "key-id",
            API_KEY: "api-key",
            ACCESS_TOKEN: "old-access",
            REFRESH_TOKEN: "old-refresh",
            REFRESH_TIME: "1.0",
        }
    )
    config_entries = SimpleNamespace(
        async_entries=Mock(return_value=[entry]),
        async_update_entry=Mock(),
    )
    TokenManager(SimpleNamespace(config_entries=config_entries), entry)

    await TokenManager.token_callback(
        SimpleNamespace(
            access_token="new-access",
            refresh_token="new-refresh",
            refresh_time=2.0,
        )
    )

    config_entries.async_update_entry.assert_called_once_with(
        entry,
        data={
            "username": "user@example.com",
            "password": "hunter2",
            KEY_ID: "key-id",
            API_KEY: "api-key",
            ACCESS_TOKEN: "new-access",
            REFRESH_TOKEN: "new-refresh",
            REFRESH_TIME: "2.0",
        },
    )


@pytest.mark.asyncio
async def test_auth_failure_requests_reauthentication(monkeypatch) -> None:
    hass = SimpleNamespace()
    entry = SimpleNamespace(async_start_reauth=Mock())
    monkeypatch.setattr(TokenManager, "hass", hass)
    monkeypatch.setattr(TokenManager, "config_entry", entry)

    @token_exception_handler
    async def action():
        raise AccessTokenError("rejected")

    with pytest.raises(ConfigEntryAuthFailed):
        await action()
    entry.async_start_reauth.assert_called_once_with(hass)


@pytest.mark.asyncio
async def test_rejected_refresh_token_starts_reauthentication(monkeypatch) -> None:
    from custom_components.wyzeapi import wyzeapy_patch

    entry = SimpleNamespace(async_start_reauth=Mock())
    hass = SimpleNamespace()
    monkeypatch.setattr(TokenManager, "hass", hass)
    monkeypatch.setattr(TokenManager, "config_entry", entry)
    monkeypatch.setattr(wyzeapy_patch, "_session", lambda: object())
    monkeypatch.setattr(
        wyzeapy_patch, "request_json_with_retries",
        AsyncMock(return_value={"code": "2002", "msg": "refresh token is error"}),
    )
    monkeypatch.setattr(WyzeAuthLib, "refresh", WyzeAuthLib.refresh)
    monkeypatch.setattr(WyzeAuthLib, "_ha_wyzeapi_http_patched", False, raising=False)
    wyzeapy_patch.patch_wyzeapy_http(hass)
    auth = WyzeAuthLib(token=SimpleNamespace(access_token="a", refresh_token="b"))

    with pytest.raises(AccessTokenError):
        await auth.refresh()
    entry.async_start_reauth.assert_called_once_with(hass)
