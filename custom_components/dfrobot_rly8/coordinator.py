"""DFRobot RLY-8 coordinator."""

import asyncio
import json
import logging
from datetime import timedelta
from typing import Any, cast

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONNECT_TIMEOUT,
    READ_TIMEOUT,
    RELAY_COUNT,
    UPDATE_INTERVAL,
    WRITE_TIMEOUT,
)

_LOGGER = logging.getLogger(__name__)


class Rly8Error(Exception):
    """Base exception for RLY-8 errors."""


class Rly8ConnectionError(Rly8Error):
    """Raised when the RLY-8 connection fails."""


class Rly8ProtocolError(Rly8Error):
    """Raised when the RLY-8 returns invalid data."""


class DFRobotRly8Client:
    """TCP JSON client for the DFRobot RLY-8."""

    _host: str
    _port: int

    _reader: asyncio.StreamReader | None
    _writer: asyncio.StreamWriter | None

    _lock: asyncio.Lock

    def __init__(self, host: str, port: int) -> None:
        """Initialize the client."""
        self._host = host
        self._port = port

        self._reader = None
        self._writer = None

        # Prevent multiple commands from being processed simultaenously.
        self._lock = asyncio.Lock()

    @property
    def host(self) -> str:
        """Return the host."""
        return self._host

    @property
    def port(self) -> int:
        """Return the port."""
        return self._port

    @property
    def connected(self) -> bool:
        """Return whether the client is connected."""
        return (
            self._reader is not None
            and self._writer is not None
            and not self._writer.is_closing()
        )

    async def async_connect(self) -> None:
        """Connect to the RLY-8."""
        if self.connected:
            return

        await self.async_disconnect()

        try:
            self._reader, self._writer = await asyncio.wait_for(
                asyncio.open_connection(
                    self.host,
                    self.port,
                ),
                timeout=CONNECT_TIMEOUT,
            )

            _LOGGER.debug(
                "Connected to DFRobot RLY-8 at %s:%s",
                self.host,
                self.port,
            )

        except (OSError, asyncio.TimeoutError) as err:
            await self.async_disconnect()

            raise Rly8ConnectionError(
                f"Unable to connect to {self.host}:{self.port}"
            ) from err

    async def async_disconnect(self) -> None:
        """Close the TCP connection."""
        writer = self._writer

        self._reader = None
        self._writer = None

        if writer is not None:
            writer.close()

            try:
                await writer.wait_closed()
            except OSError:
                pass

    async def async_request(
        self,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Send one JSON command and receive one JSON object."""
        await self.async_connect()

        if self._reader is None or self._writer is None:
            raise Rly8ConnectionError("RLY-8 is not connected.")

        async with self._lock:
            try:
                message = json.dumps(payload, separators=(",", ":")).encode("utf-8")

                self._writer.write(message)

                await asyncio.wait_for(self._writer.drain(), timeout=WRITE_TIMEOUT)

                response = await asyncio.wait_for(
                    self._read_json_object(), timeout=READ_TIMEOUT
                )

                return response
            except (
                Rly8ConnectionError,
                Rly8ProtocolError,
                asyncio.TimeoutError,
                OSError,
            ) as err:
                await self.async_disconnect()

                if isinstance(err, Rly8Error):
                    raise

                raise Rly8ConnectionError("Communication with RLY-8 failed.") from err

        raise Rly8ConnectionError("RLY-8 request failed")

    async def _read_json_object(self) -> dict[str, Any]:
        if self._reader is None:
            raise Rly8ConnectionError("RLY-8 is not connected.")

        decoder = json.JSONDecoder()
        buffer = bytearray()

        while True:
            chunk = await self._reader.read(1024)

            if not chunk:
                raise Rly8ConnectionError("RLY-8 closed connection.")

            buffer.extend(chunk)

            try:
                result, _ = decoder.raw_decode(buffer.decode("utf-8"))

                if not isinstance(result, dict):
                    raise Rly8ProtocolError("Response is not a dict.")

                return cast(dict[str, Any], result)
            except ValueError:
                continue

    async def async_get_relay_status(self) -> list[bool]:
        """Read all eight relay states."""
        response = await self.async_request({"get": "relayStatus"})

        states: list[bool] = []

        for relay in range(1, RELAY_COUNT + 1):
            key = f"relay{relay}"
            value = response.get(key)

            if value == "on":
                states.append(True)
            elif value == "off":
                states.append(False)
            else:
                raise Rly8ProtocolError(f"Invalid value for {key}: {value!r}")

        return states

    async def async_set_relay(
        self,
        relay: int,
        state: bool,
    ) -> None:
        """Set one relay."""
        if not 1 <= relay <= RELAY_COUNT:
            raise ValueError(f"Invalid relay number: {relay}")

        response = await self.async_request(
            {
                f"relay{relay}": "on" if state else "off",
            }
        )

        if response.get("resp") != "ok":
            raise Rly8ProtocolError(f"RLY-8 rejected command: {response!r}")

    async def async_get_device_name(self) -> str | None:
        """Read the device name if supported."""
        response = await self.async_request({"get": "name"})

        name = response.get("name")

        if name is None:
            return None

        if not isinstance(name, str):
            raise Rly8ProtocolError(f"Invalid device name: {name!r}")

        return name

    async def get_device_version(self) -> str | None:
        """Read the device version if supported."""
        response = await self.async_request({"get": "version"})

        version = response.get("version")

        if version is None:
            return None

        if not isinstance(version, str):
            raise Rly8ProtocolError(f"Invalid device version: {version!r}")

        return version


class DFRobotRly8Coordinator(DataUpdateCoordinator[list[bool]]):  # type: ignore[misc]
    """Device coordinator."""

    _client: DFRobotRly8Client

    _device_name: str | None
    _device_version: str | None

    _relay_locks: dict[int, asyncio.Lock]

    def __init__(
        self,
        hass: HomeAssistant,
        host: str,
        port: int,
    ) -> None:
        """Create the device coordinator."""
        self._client = DFRobotRly8Client(host, port)

        self._relay_locks = {
            relay: asyncio.Lock() for relay in range(1, RELAY_COUNT + 1)
        }

        super().__init__(
            hass,
            _LOGGER,
            name="DFRobot RLY-8",
            update_interval=timedelta(seconds=UPDATE_INTERVAL),
            always_update=False,
        )

    @property
    def host(self) -> str:
        """Return the host."""
        return self._client.host

    @property
    def port(self) -> int:
        """Return the port."""
        return self._client.port

    @property
    def client(self) -> DFRobotRly8Client:
        """Return the client."""
        return self._client

    @property
    def device_name(self) -> str | None:
        """Return the device name."""
        return self._device_name

    @property
    def device_version(self) -> str | None:
        """Return the device version."""
        return self._device_version

    async def _async_setup(self) -> None:
        """Perform one-time device setup."""
        self._device_name = await self.client.async_get_device_name()
        self._device_version = await self.client.get_device_version()

    async def _async_update_data(self) -> list[bool]:
        """Fetch the latest relay states."""
        try:
            return await self.client.async_get_relay_status()
        except Rly8Error as err:
            raise UpdateFailed(f"Unable to fetch relay states: {err}") from err

    async def async_set_relay(self, relay: int, state: bool) -> None:
        """Set one relay."""
        try:
            await self.client.async_set_relay(relay, state)

            # Trigger a refresh
            await self.async_request_refresh()
        except Rly8Error as err:
            raise UpdateFailed(f"Unable to set relay {relay}: {err}") from err

    async def async_pulse_relay(self, relay: int, duration: float) -> None:
        """Pulse a relay."""
        if not 1 <= relay <= RELAY_COUNT:
            raise ValueError(f"Invalid relay number: {relay}")

        lock = self._relay_locks[relay]

        async with lock:
            await self.client.async_set_relay(relay, True)

            try:
                await asyncio.sleep(duration)
            finally:
                await self.client.async_set_relay(relay, False)

        await self.async_request_refresh()

    async def async_shutdown(self) -> None:
        """Shutdown the coordinator."""
        await self.client.async_disconnect()
