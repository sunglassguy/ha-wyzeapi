"""Tests for shared camera polling."""

from types import SimpleNamespace
from unittest.mock import Mock, patch

from custom_components.wyzeapi.switch import _register_camera_updates


def test_polling_survives_missing_power_switch_and_unregisters() -> None:
    camera = SimpleNamespace(mac="AA:BB", nickname="Doorbell", last_event_ts=0)
    service = SimpleNamespace(register_updater=Mock(), unregister_updater=Mock())
    entry = SimpleNamespace(async_on_unload=Mock())
    hass = SimpleNamespace(bus=SimpleNamespace(async_fire=Mock()))

    _register_camera_updates(hass, entry, service, camera)
    service.register_updater.assert_called_once_with(camera, 30)
    callback = camera.callback_function
    with patch("custom_components.wyzeapi.switch.async_dispatcher_send") as send:
        camera.last_event_ts = 1
        callback(camera)
        camera.last_event_ts = 2
        camera.last_event = SimpleNamespace(file_list=[], tag_list=["motion"])
        callback(camera)
        callback(camera)
        assert send.call_count == 3
        assert hass.bus.async_fire.call_count == 1
        entry.async_on_unload.call_args.args[0]()
        callback(camera)
        assert send.call_count == 3
    service.unregister_updater.assert_called_once_with(camera)
