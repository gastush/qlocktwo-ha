"""Tests for the Qlocktwo integration against a fake device HTTP server."""

from __future__ import annotations

import base64
from datetime import timedelta
import json
import socket
from typing import Any

import aiohttp
from aiohttp import web
import pytest

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.qlocktwo.const import DOMAIN

IMAGE_BYTES = b"\x89PNG\r\n\x1a\n" + b"0" * 32


class FakeQlocktwo:
    """Small fake of the Qlocktwo web API."""

    def __init__(self) -> None:
        """Initialize the state."""
        self.color: dict[str, Any] = {
            "r": 255,
            "g": 255,
            "b": 255,
            "brightness": 62,
            "on": True,
        }
        self.countdown: dict[str, Any] = {
            "at": None,
            "fireworks": 10.0,
            "state": "idle",
        }
        self.alarms: dict[str, Any] = {"at": "07:30", "fireworks": 10.0}
        self.image: dict[str, Any] = {
            "active": False,
            "width": 11,
            "height": 10,
            "pixels": None,
        }
        self.last_countdown_body: dict[str, Any] | None = None
        self.requests: list[tuple[str, str]] = []

    async def _read_json(self, request: web.Request) -> dict[str, Any]:
        """Read a JSON body."""
        try:
            return await request.json()
        except (json.JSONDecodeError, ValueError):
            return {}

    async def handle_get_color(self, request: web.Request) -> web.Response:
        """GET /color."""
        self.requests.append(("GET", "/color"))
        return web.json_response(self.color)

    async def handle_get_power(self, request: web.Request) -> web.Response:
        """GET /power."""
        self.requests.append(("GET", "/power"))
        return web.json_response({"on": self.color["on"]})

    async def handle_get_countdown(self, request: web.Request) -> web.Response:
        """GET /countdown."""
        self.requests.append(("GET", "/countdown"))
        return web.json_response(self.countdown)

    async def handle_get_alarms(self, request: web.Request) -> web.Response:
        """GET /alarms."""
        self.requests.append(("GET", "/alarms"))
        return web.json_response(self.alarms)

    async def handle_get_image(self, request: web.Request) -> web.Response:
        """GET /image."""
        self.requests.append(("GET", "/image"))
        return web.json_response(self.image)

    async def handle_post_color(self, request: web.Request) -> web.Response:
        """POST /color."""
        self.requests.append(("POST", "/color"))
        data = await self._read_json(request)
        try:
            r = max(0, min(255, int(data["r"])))
            g = max(0, min(255, int(data["g"])))
            b = max(0, min(255, int(data["b"])))
        except (KeyError, TypeError, ValueError):
            return web.json_response({"error": "bad rgb"}, status=400)
        brightness = self.color["brightness"]
        if "brightness" in data:
            brightness = max(0, min(255, int(data["brightness"])))
        self.color = {
            "r": r,
            "g": g,
            "b": b,
            "brightness": brightness,
            "on": self.color["on"],
        }
        return web.json_response(self.color)

    async def handle_post_power(self, request: web.Request) -> web.Response:
        """POST /power."""
        self.requests.append(("POST", "/power"))
        data = await self._read_json(request)
        if "on" not in data:
            return web.json_response({"error": "use on=true or on=false"}, status=400)
        self.color["on"] = bool(data["on"])
        return web.json_response({"on": self.color["on"]})

    async def handle_post_countdown(self, request: web.Request) -> web.Response:
        """POST /countdown."""
        self.requests.append(("POST", "/countdown"))
        body = await self._read_json(request)
        self.last_countdown_body = body
        fireworks = float(body.get("fireworks", 10.0))
        at = 1234567890.0
        if "at" in body:
            pass
        elif "minutes" in body:
            at = 2000000000.0
        elif "seconds" in body:
            at = 2000000000.0
        else:
            return web.json_response({"error": "no time"}, status=400)
        self.countdown = {
            "at": at,
            "fireworks": fireworks,
            "state": "pending",
            "remaining": 100.0,
        }
        return web.json_response(self.countdown)

    async def handle_cancel_countdown(self, request: web.Request) -> web.Response:
        """POST /countdown/cancel."""
        self.requests.append(("POST", "/countdown/cancel"))
        self.countdown = {
            "at": None,
            "fireworks": self.countdown["fireworks"],
            "state": "idle",
        }
        return web.json_response(self.countdown)

    async def handle_post_alarms(self, request: web.Request) -> web.Response:
        """POST /alarms."""
        self.requests.append(("POST", "/alarms"))
        data = await self._read_json(request)
        if "at" not in data:
            return web.json_response({"error": "use at=HH:MM"}, status=400)
        if data["at"] is None:
            self.alarms = {
                "at": None,
                "fireworks": self.alarms["fireworks"],
            }
        else:
            self.alarms = {
                "at": str(data["at"]),
                "fireworks": float(data.get("fireworks", 10.0)),
            }
        return web.json_response(self.alarms)

    async def handle_post_image(self, request: web.Request) -> web.Response:
        """POST /image."""
        self.requests.append(("POST", "/image"))
        data = await request.read()
        if not data or len(data) > 10 * 1024 * 1024:
            return web.json_response({"error": "bad image size"}, status=400)
        self.image = {
            "active": True,
            "width": 11,
            "height": 10,
            "pixels": [[10, 20, 30]] * 110,
        }
        return web.json_response(
            {"ok": True, "width": 11, "height": 10, "pixels": 110}
        )

    async def handle_clear_image(self, request: web.Request) -> web.Response:
        """POST /image/clear."""
        self.requests.append(("POST", "/image/clear"))
        self.image = {
            "active": False,
            "width": 11,
            "height": 10,
            "pixels": None,
        }
        return web.json_response({"ok": True})

    def make_app(self) -> web.Application:
        """Build the aiohttp application."""
        app = web.Application()
        app.router.add_get("/color", self.handle_get_color)
        app.router.add_get("/power", self.handle_get_power)
        app.router.add_get("/countdown", self.handle_get_countdown)
        app.router.add_get("/alarms", self.handle_get_alarms)
        app.router.add_get("/image", self.handle_get_image)
        app.router.add_post("/color", self.handle_post_color)
        app.router.add_post("/power", self.handle_post_power)
        app.router.add_post("/countdown", self.handle_post_countdown)
        app.router.add_post("/countdown/cancel", self.handle_cancel_countdown)
        app.router.add_post("/alarms", self.handle_post_alarms)
        app.router.add_post("/image", self.handle_post_image)
        app.router.add_post("/image/clear", self.handle_clear_image)
        return app


@pytest.fixture
async def fake_device(socket_enabled):
    """Start the fake Qlocktwo server on a free local port."""
    device = FakeQlocktwo()
    runner = web.AppRunner(device.make_app())
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    assert site._server is not None
    device.port = site._server.sockets[0].getsockname()[1]
    yield device
    await runner.cleanup()


@pytest.fixture
def qlocktwo_entry(fake_device) -> MockConfigEntry:
    """Return a config entry for the fake device."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Qlocktwo",
        data={CONF_HOST: "127.0.0.1", CONF_PORT: fake_device.port},
        unique_id=f"127.0.0.1:{fake_device.port}",
    )


async def test_config_flow_and_entities(
    hass: HomeAssistant, fake_device: FakeQlocktwo, enable_custom_integrations
) -> None:
    """The config flow creates an entry and all entities expose the API data."""
    assert await async_setup_component(hass, "homeassistant", {})

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] == "form"
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_HOST: "127.0.0.1", CONF_PORT: fake_device.port},
    )
    await hass.async_block_till_done()
    assert result["type"] == "create_entry"
    entry = result["result"]
    assert entry.state is ConfigEntryState.LOADED

    light = hass.states.get("light.qlocktwo")
    assert light.state == "on"
    assert light.attributes["rgb_color"] == (255, 255, 255)
    assert light.attributes["brightness"] == 62

    color = hass.states.get("sensor.qlocktwo_color")
    assert color.state == "#ffffff"
    assert color.attributes["r"] == 255
    assert color.attributes["g"] == 255
    assert color.attributes["b"] == 255
    assert color.attributes["brightness"] == 62
    assert color.attributes["on"] is True

    power = hass.states.get("sensor.qlocktwo_power")
    assert power.state == "on"
    assert power.attributes["on"] is True

    countdown = hass.states.get("sensor.qlocktwo_countdown")
    assert countdown.state == "idle"
    assert countdown.attributes["at"] is None
    assert countdown.attributes["fireworks"] == 10.0

    alarm = hass.states.get("sensor.qlocktwo_alarm")
    assert alarm.state == "07:30"
    assert alarm.attributes["at"] == "07:30"
    assert alarm.attributes["fireworks"] == 10.0

    image = hass.states.get("sensor.qlocktwo_image")
    assert image.state == "none"
    assert image.attributes["active"] is False
    assert image.attributes["width"] == 11
    assert image.attributes["height"] == 10
    assert image.attributes["pixels"] is None

    # The config flow aborts when the same device is added again.
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_HOST: "127.0.0.1", CONF_PORT: fake_device.port},
    )
    assert result["type"] == "abort"
    assert result["reason"] == "already_configured"


async def test_config_flow_cannot_connect(
    hass: HomeAssistant, enable_custom_integrations, socket_enabled
) -> None:
    """A closed port gives the cannot_connect form error."""
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_HOST: "127.0.0.1", CONF_PORT: port},
    )
    assert result["type"] == "form"
    assert result["errors"] == {"base": "cannot_connect"}


async def test_light_entity(
    hass: HomeAssistant, fake_device: FakeQlocktwo, qlocktwo_entry, enable_custom_integrations
) -> None:
    """The light entity sets color, brightness and power."""
    qlocktwo_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(qlocktwo_entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        "light",
        "turn_on",
        {
            "entity_id": "light.qlocktwo",
            "rgb_color": [255, 0, 128],
            "brightness": 100,
        },
        blocking=True,
    )
    await hass.async_block_till_done()
    assert fake_device.color == {
        "r": 255,
        "g": 0,
        "b": 128,
        "brightness": 100,
        "on": True,
    }
    state = hass.states.get("light.qlocktwo")
    assert state.state == "on"
    assert state.attributes["rgb_color"] == (255, 0, 128)
    assert state.attributes["brightness"] == 100

    await hass.services.async_call(
        "light",
        "turn_off",
        {"entity_id": "light.qlocktwo"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert fake_device.color["on"] is False
    assert hass.states.get("light.qlocktwo").state == "off"

    await hass.services.async_call(
        "light",
        "turn_on",
        {"entity_id": "light.qlocktwo"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert fake_device.color["on"] is True
    assert hass.states.get("light.qlocktwo").state == "on"


async def test_service_actions(
    hass: HomeAssistant,
    fake_device: FakeQlocktwo,
    qlocktwo_entry,
    enable_custom_integrations,
    tmp_path,
) -> None:
    """The integration actions call every API endpoint and refresh the entities."""
    qlocktwo_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(qlocktwo_entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        DOMAIN,
        "set_color",
        {"r": 1, "g": 2, "b": 3, "brightness": 50},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert fake_device.color == {
        "r": 1,
        "g": 2,
        "b": 3,
        "brightness": 50,
        "on": True,
    }
    assert hass.states.get("sensor.qlocktwo_color").state == "#010203"

    await hass.services.async_call(
        DOMAIN, "set_power", {"on": False}, blocking=True
    )
    await hass.async_block_till_done()
    assert fake_device.color["on"] is False
    assert hass.states.get("light.qlocktwo").state == "off"
    assert hass.states.get("sensor.qlocktwo_power").state == "off"

    await hass.services.async_call(
        DOMAIN,
        "set_countdown",
        {"minutes": 5, "fireworks": 7},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert fake_device.last_countdown_body == {
        "minutes": 5.0,
        "fireworks": 7.0,
    }
    countdown = hass.states.get("sensor.qlocktwo_countdown")
    assert countdown.state == "pending"
    assert countdown.attributes["fireworks"] == 7.0
    assert countdown.attributes["remaining"] == 100.0

    await hass.services.async_call(
        DOMAIN, "set_countdown", {"at": "2027-01-01T00:00"}, blocking=True
    )
    await hass.async_block_till_done()
    assert fake_device.last_countdown_body == {
        "at": "2027-01-01T00:00",
        "fireworks": 10.0,
    }

    await hass.services.async_call(
        DOMAIN, "cancel_countdown", {}, blocking=True
    )
    await hass.async_block_till_done()
    assert hass.states.get("sensor.qlocktwo_countdown").state == "idle"

    await hass.services.async_call(
        DOMAIN, "set_alarm", {"at": "08:15", "fireworks": 5}, blocking=True
    )
    await hass.async_block_till_done()
    assert fake_device.alarms == {"at": "08:15", "fireworks": 5.0}
    alarm = hass.states.get("sensor.qlocktwo_alarm")
    assert alarm.state == "08:15"
    assert alarm.attributes["fireworks"] == 5.0

    await hass.services.async_call(
        DOMAIN, "set_alarm", {"at": None}, blocking=True
    )
    await hass.async_block_till_done()
    assert fake_device.alarms == {"at": None, "fireworks": 5.0}
    assert hass.states.get("sensor.qlocktwo_alarm").state == "off"

    image_file = tmp_path / "clock.png"
    image_file.write_bytes(IMAGE_BYTES)
    await hass.services.async_call(
        DOMAIN,
        "upload_image",
        {"image_path": str(image_file)},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert fake_device.image["active"] is True
    image = hass.states.get("sensor.qlocktwo_image")
    assert image.state == "active"
    assert image.attributes["active"] is True
    assert image.attributes["pixels"] == [[10, 20, 30]] * 110

    await hass.services.async_call(
        DOMAIN,
        "clear_image",
        {},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert fake_device.image["active"] is False
    assert hass.states.get("sensor.qlocktwo_image").state == "none"

    await hass.services.async_call(
        DOMAIN,
        "upload_image",
        {"image_base64": base64.b64encode(IMAGE_BYTES).decode()},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert hass.states.get("sensor.qlocktwo_image").state == "active"

    # Input checks.
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "set_countdown", {}, blocking=True
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "set_countdown",
            {"minutes": 1, "seconds": 30},
            blocking=True,
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "set_alarm", {"at": "7:30"}, blocking=True
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "upload_image",
            {"image_path": str(image_file), "image_base64": "AAAA"},
            blocking=True,
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "upload_image", {"image_base64": "!!!"}, blocking=True
        )


async def test_alarm_time_buttons_and_events(
    hass: HomeAssistant,
    fake_device: FakeQlocktwo,
    qlocktwo_entry,
    enable_custom_integrations,
) -> None:
    """The alarm time, buttons and state events work."""
    qlocktwo_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(qlocktwo_entry.entry_id)
    await hass.async_block_till_done()

    events: dict[str, list[dict[str, Any]]] = {}
    for event_type in (
        "qlocktwo_countdown_started",
        "qlocktwo_countdown_cancelled",
        "qlocktwo_fireworks_started",
        "qlocktwo_fireworks_ended",
        "qlocktwo_alarm_changed",
    ):
        events[event_type] = []
        hass.bus.async_listen(
            event_type,
            lambda event, event_type=event_type: events[event_type].append(
                event.data
            ),
        )

    # Initial entities.
    alarm_time = hass.states.get("time.qlocktwo_alarm")
    assert alarm_time.state == "07:30:00"
    cancel_button = hass.states.get("button.qlocktwo_cancel_countdown")
    assert cancel_button.state == "unavailable"
    clear_button = hass.states.get("button.qlocktwo_clear_alarm")
    assert clear_button.state == "unknown"

    # Set the alarm time from the time entity, keeping the fireworks time.
    await hass.services.async_call(
        "time",
        "set_value",
        {"entity_id": "time.qlocktwo_alarm", "time": "08:45:00"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert fake_device.alarms == {"at": "08:45", "fireworks": 10.0}
    assert hass.states.get("time.qlocktwo_alarm").state == "08:45:00"
    assert events["qlocktwo_alarm_changed"] == [
        {
            "entry_id": qlocktwo_entry.entry_id,
            "at": "08:45",
            "fireworks": 10.0,
            "previous_at": "07:30",
        }
    ]

    # The clear alarm button clears the alarm and becomes unavailable.
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.qlocktwo_clear_alarm"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert fake_device.alarms == {"at": None, "fireworks": 10.0}
    assert hass.states.get("time.qlocktwo_alarm").state == "unknown"
    assert hass.states.get("button.qlocktwo_clear_alarm").state == "unavailable"
    assert events["qlocktwo_alarm_changed"][-1] == {
        "entry_id": qlocktwo_entry.entry_id,
        "at": None,
        "fireworks": 10.0,
        "previous_at": "08:45",
    }

    # Start a countdown: started event, cancel button becomes available.
    await hass.services.async_call(
        DOMAIN, "set_countdown", {"minutes": 5}, blocking=True
    )
    await hass.async_block_till_done()
    assert hass.states.get("button.qlocktwo_cancel_countdown").state == "unknown"
    assert len(events["qlocktwo_countdown_started"]) == 1
    started = events["qlocktwo_countdown_started"][0]
    assert started["entry_id"] == qlocktwo_entry.entry_id
    assert started["at"] == fake_device.countdown["at"]
    assert started["fireworks"] == 10.0
    assert started["state"] == "pending"

    # Press cancel: cancelled event, cancel button becomes unavailable.
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.qlocktwo_cancel_countdown"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert fake_device.countdown["state"] == "idle"
    assert len(events["qlocktwo_countdown_cancelled"]) == 1
    assert events["qlocktwo_countdown_cancelled"][0] == {
        "entry_id": qlocktwo_entry.entry_id,
        "at": 2000000000.0,
    }
    assert hass.states.get("button.qlocktwo_cancel_countdown").state == "unavailable"

    # A device state change to fireworks fires the fireworks started event.
    fake_device.countdown = {
        "at": 2000000000.0,
        "fireworks": 10.0,
        "state": "fireworks",
        "at_text": "2033-05-18 03:33:20",
        "remaining": 9.5,
    }
    coordinator = hass.config_entries.async_entries(DOMAIN)[0].runtime_data
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.qlocktwo_countdown").state == "fireworks"
    assert events["qlocktwo_fireworks_started"] == [
        {
            "entry_id": qlocktwo_entry.entry_id,
            "at": 2000000000.0,
            "at_text": "2033-05-18 03:33:20",
            "fireworks": 10.0,
        }
    ]

    # Back to idle: fireworks ended event.
    fake_device.countdown = {
        "at": 2000000000.0,
        "fireworks": 10.0,
        "state": "idle",
    }
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert events["qlocktwo_fireworks_ended"] == [
        {
            "entry_id": qlocktwo_entry.entry_id,
            "at": 2000000000.0,
            "fireworks": 10.0,
        }
    ]


async def test_options_flow(
    hass: HomeAssistant,
    fake_device: FakeQlocktwo,
    qlocktwo_entry,
    enable_custom_integrations,
    socket_enabled,
) -> None:
    """The options flow changes host, port and poll interval and reloads."""
    qlocktwo_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(qlocktwo_entry.entry_id)
    await hass.async_block_till_done()
    assert qlocktwo_entry.runtime_data.update_interval == timedelta(seconds=2)

    # Start a second fake device with a different color and alarm.
    second_device = FakeQlocktwo()
    second_device.color = {
        "r": 255,
        "g": 0,
        "b": 0,
        "brightness": 40,
        "on": True,
    }
    second_device.alarms = {"at": "09:00", "fireworks": 5.0}
    runner = web.AppRunner(second_device.make_app())
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        assert site._server is not None
        second_port = site._server.sockets[0].getsockname()[1]

        result = await hass.config_entries.options.async_init(
            qlocktwo_entry.entry_id
        )
        assert result["type"] == "form"
        assert result["step_id"] == "init"

        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            user_input={
                CONF_HOST: "127.0.0.1",
                CONF_PORT: second_port,
                "scan_interval": 5,
            },
        )
        await hass.async_block_till_done()
        assert result["type"] == "create_entry"
        assert qlocktwo_entry.data == {
            CONF_HOST: "127.0.0.1",
            CONF_PORT: second_port,
        }
        assert qlocktwo_entry.options == {"scan_interval": 5}
        assert qlocktwo_entry.unique_id == f"127.0.0.1:{second_port}"
        assert qlocktwo_entry.state is ConfigEntryState.LOADED
        assert qlocktwo_entry.runtime_data.update_interval == timedelta(seconds=5)
        assert second_device.requests
        assert hass.states.get("sensor.qlocktwo_color").state == "#ff0000"
        assert hass.states.get("sensor.qlocktwo_alarm").state == "09:00"
    finally:
        await runner.cleanup()

    # A connection error keeps the form open and the entry unchanged.
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    closed_port = sock.getsockname()[1]
    sock.close()
    result = await hass.config_entries.options.async_init(qlocktwo_entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_HOST: "127.0.0.1",
            CONF_PORT: closed_port,
            "scan_interval": 3,
        },
    )
    assert result["type"] == "form"
    assert result["errors"] == {"base": "cannot_connect"}
    assert qlocktwo_entry.data[CONF_PORT] == second_port
    assert qlocktwo_entry.options == {"scan_interval": 5}
    assert qlocktwo_entry.runtime_data.update_interval == timedelta(seconds=5)

    # An empty host shows a field error.
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_HOST: "   ",
            CONF_PORT: second_port,
            "scan_interval": 3,
        },
    )
    assert result["type"] == "form"
    assert result["errors"] == {CONF_HOST: "invalid_host"}

    # The address of another config entry aborts as already configured.
    other_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Other Qlocktwo",
        data={CONF_HOST: "127.0.0.1", CONF_PORT: fake_device.port},
        unique_id=f"127.0.0.1:{fake_device.port}",
    )
    other_entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_HOST: "127.0.0.1",
            CONF_PORT: fake_device.port,
            "scan_interval": 3,
        },
    )
    assert result["type"] == "abort"
    assert result["reason"] == "already_configured"
    assert qlocktwo_entry.data[CONF_PORT] == second_port
    assert qlocktwo_entry.options == {"scan_interval": 5}
