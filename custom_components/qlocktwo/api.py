"""HTTP client for the Qlocktwo web API."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import aiohttp

CLIENT_TIMEOUT = aiohttp.ClientTimeout(total=10)


class QlocktwoError(Exception):
    """Base error for the Qlocktwo API."""


class QlocktwoConnectionError(QlocktwoError):
    """The Qlocktwo device can not be reached."""


class QlocktwoAPIError(QlocktwoError):
    """The Qlocktwo device returned an error."""


class QlocktwoAPI:
    """Client for the Qlocktwo HTTP API."""

    def __init__(self, host: str, port: int, session: aiohttp.ClientSession) -> None:
        """Initialize the client."""
        self.host = host
        self.port = port
        self._session = session
        self.base_url = f"http://{host}:{port}"

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any = None,
        data: bytes | None = None,
        content_type: str | None = None,
    ) -> dict[str, Any]:
        """Send a request and return the JSON object."""
        headers: dict[str, str] = {}
        if content_type is not None:
            headers["Content-Type"] = content_type
        url = f"{self.base_url}{path}"
        try:
            async with self._session.request(
                method,
                url,
                json=json_body,
                data=data,
                headers=headers,
                timeout=CLIENT_TIMEOUT,
            ) as response:
                text = await response.text()
                try:
                    payload = json.loads(text) if text else {}
                except ValueError:
                    payload = None
                if response.status >= 400:
                    message = (
                        payload.get("error")
                        if isinstance(payload, dict)
                        else None
                    )
                    raise QlocktwoAPIError(message or f"HTTP {response.status} on {path}")
                if not isinstance(payload, dict):
                    raise QlocktwoAPIError(f"Bad JSON from {path}")
                return payload
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise QlocktwoConnectionError(str(err)) from err

    async def async_get_color(self) -> dict[str, Any]:
        """Get the current color, brightness and display state."""
        return await self._request("GET", "/color")

    async def async_set_color(
        self,
        r: int,
        g: int,
        b: int,
        brightness: int | None = None,
    ) -> dict[str, Any]:
        """Set the color and optional brightness."""
        body: dict[str, Any] = {"r": r, "g": g, "b": b}
        if brightness is not None:
            body["brightness"] = brightness
        return await self._request("POST", "/color", json_body=body)

    async def async_get_power(self) -> dict[str, Any]:
        """Get the display power state."""
        return await self._request("GET", "/power")

    async def async_set_power(self, on: bool) -> dict[str, Any]:
        """Turn the display on or off."""
        return await self._request("POST", "/power", json_body={"on": on})

    async def async_get_countdown(self) -> dict[str, Any]:
        """Get the countdown state."""
        return await self._request("GET", "/countdown")

    async def async_set_countdown(self, body: dict[str, Any]) -> dict[str, Any]:
        """Start or change the countdown."""
        return await self._request("POST", "/countdown", json_body=body)

    async def async_cancel_countdown(self) -> dict[str, Any]:
        """Cancel the countdown."""
        return await self._request("POST", "/countdown/cancel", json_body={})

    async def async_get_alarms(self) -> dict[str, Any]:
        """Get the daily alarm."""
        return await self._request("GET", "/alarms")

    async def async_set_alarm(
        self, at: str | None, fireworks: float | None = None
    ) -> dict[str, Any]:
        """Set or clear (at=None) the daily alarm."""
        body: dict[str, Any] = {"at": at}
        if at is not None and fireworks is not None:
            body["fireworks"] = fireworks
        return await self._request("POST", "/alarms", json_body=body)

    async def async_get_image(self) -> dict[str, Any]:
        """Get the uploaded image state and raster pixels."""
        return await self._request("GET", "/image")

    async def async_upload_image(self, data: bytes) -> dict[str, Any]:
        """Upload an image file. The device rasterizes it to 11x10 pixels."""
        return await self._request(
            "POST",
            "/image",
            data=data,
            content_type="application/octet-stream",
        )

    async def async_clear_image(self) -> dict[str, Any]:
        """Remove the uploaded image."""
        return await self._request("POST", "/image/clear", json_body={})
