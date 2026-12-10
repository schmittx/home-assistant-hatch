"""The Hatch integration."""

from __future__ import annotations

import datetime
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity, EntityDescription
from homeassistant.helpers.event import async_track_point_in_utc_time

from .api.const import DEFAULT_SAVE_ENABLED
from .api.device import Device as HatchDevice
from .api.rest_mini import RestMini as HatchRestMini
from .api.rest_plus import RestPlus as HatchRestPlus
from .const import (
    DEVICES,
    DOMAIN,
    ENTITIES,
    EXPIRATION_LISTENER,
    MANUFACTURER,
    MQTT_CONNECTION,
)

PLATFORMS = [
    Platform.LIGHT,
    Platform.MEDIA_PLAYER,
    Platform.NUMBER,
    Platform.SCENE,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, config_entry: ConfigEntry):
    """Async setup entry."""
    data = {}
    email = config_entry.data[CONF_EMAIL]
    password = config_entry.data[CONF_PASSWORD]

    async def setup_connection(arg):
        from awscrt.mqtt import Connection

        from .api import get_devices

        _LOGGER.debug("[%s] Updating credentials: %s", config_entry.title, arg)
        client_session = async_get_clientsession(hass)

        def disconnect():
            _LOGGER.debug("[%s] Disconnected", config_entry.title)

        def resumed():
            _LOGGER.debug("[%s] Resumed", config_entry.title)

        if MQTT_CONNECTION in data:
            mqtt_connection: Connection = data[MQTT_CONNECTION]
            try:
                mqtt_connection.disconnect().result()
            except Exception as error:
                _LOGGER.debug(
                    "[%s] mqtt_connection disconnect failed during reconnect: %s",
                    config_entry.title,
                    error,
                )

        _, mqtt_connection, devices, expiration_time = await get_devices(
            email=email,
            password=password,
            client_session=client_session,
            on_connection_interrupted=disconnect,
            on_connection_resumed=resumed,
            save_response_enabled=DEFAULT_SAVE_ENABLED,
        )
        _LOGGER.debug(
            "[%s] Credentials expire at: %s",
            config_entry.title,
            datetime.datetime.fromtimestamp(expiration_time),
        )
        data[MQTT_CONNECTION] = mqtt_connection

        if ENTITIES in list(data.keys()):
            _LOGGER.debug(
                "[%s] Updating existing entities: %s",
                config_entry.title,
                data[ENTITIES],
            )
            for device in devices:
                if device:
                    _LOGGER.debug(
                        "[%s] Looping new devices: %s, %s",
                        config_entry.title,
                        device.info.thing_name,
                        device.info.name,
                    )
                for entity in data[ENTITIES]:
                    _LOGGER.debug(
                        "[%s] Looping existing entities: %s, %s",
                        config_entry.title,
                        entity.unique_id,
                        entity.name,
                    )
                    if device and device.info.mac_address in entity.unique_id:
                        _LOGGER.debug(
                            "[%s] Matched and replacing entity's device",
                            config_entry.title,
                        )
                        entity.replace_device(device)
        else:
            data[DEVICES] = devices
            data[ENTITIES] = []

        data[EXPIRATION_LISTENER] = async_track_point_in_utc_time(
            hass,
            setup_connection,
            datetime.datetime.fromtimestamp(expiration_time - 60),
        )

    await setup_connection("Initial setup")

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][config_entry.entry_id] = data

    await hass.config_entries.async_forward_entry_setups(config_entry, PLATFORMS)

    return True


async def async_update_options(hass: HomeAssistant, config_entry: ConfigEntry):
    """Async update options."""
    await hass.config_entries.async_reload(config_entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, config_entry: ConfigEntry):
    """Async unload entry."""
    _LOGGER.debug("[%s] Unload entry", config_entry.title)
    from awscrt.mqtt import Connection

    unload_ok = await hass.config_entries.async_unload_platforms(
        config_entry, PLATFORMS
    )
    if unload_ok:
        mqtt_connection: Connection = hass.data[DOMAIN][config_entry.entry_id][
            MQTT_CONNECTION
        ]
        try:
            mqtt_connection.disconnect().result()
        except Exception as error:
            _LOGGER.debug(
                "[%s] mqtt_connection disconnect failed during unload: %s",
                config_entry.title,
                error,
            )
        hass.data[DOMAIN][config_entry.entry_id][EXPIRATION_LISTENER]()
        hass.data[DOMAIN].pop(config_entry.entry_id)

    return unload_ok


class HatchEntity(Entity):
    """Representation of a Hatch entity."""

    translation_key: str | None = "all"

    def __init__(
        self,
        device: HatchRestMini | HatchRestPlus,
        entity_description: EntityDescription | None = None,
    ) -> None:
        """Initialize device."""
        self.device = device
        self.device.register_callback(self._update_local_state)
        if entity_description:
            self.entity_description = entity_description

    def replace_device(self, device) -> None:
        """Replace device."""
        self.device.remove_callback(self._update_local_state)
        self.device = device
        self.device.register_callback(self._update_local_state)

    async def async_added_to_hass(self) -> None:
        """Async added to HASS."""
        if self.device.is_connected:
            self._update_local_state()

    def _update_local_state(self) -> None:
        if self.platform is None:
            return
        _LOGGER.debug("[%s] Updating Home Assistant state", self.entity_id)
        self.schedule_update_ha_state()

    @property
    def should_poll(self) -> bool:
        """Return True if entity has to be polled for state.

        False if entity pushes its state to HA.
        """
        return False

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        return self.device.is_connected

    @property
    def device_info(self) -> DeviceInfo | None:
        """Return device specific attributes.

        Implemented by platform classes.
        """
        if mac_address := self.device.info.mac_address:
            return DeviceInfo(
                identifiers={(DOMAIN, mac_address)},
                manufacturer=MANUFACTURER,
                model=self.device.info.model,
                name=self.device.info.name,
                sw_version=self.device.firmware_version,
                hw_version=self.device.info.hardware_version,
            )
        return None

    @property
    def name(self) -> str | None:
        """Return the name of the entity."""
        name = self.device.info.name
        if description := self.entity_description.name:
            return f"{name} {description}"
        return name

    @property
    def unique_id(self) -> str | None:
        """Return a unique ID."""
        unique_id = self.device.info.mac_address
        if key := self.entity_description.key:
            return f"{unique_id}-{key}"
        return unique_id
