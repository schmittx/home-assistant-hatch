"""Support for Hatch sensor entities."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, SIGNAL_STRENGTH_DECIBELS_MILLIWATT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType

from . import HatchEntity
from .const import DEVICES, DOMAIN, ENTITIES


@dataclass(frozen=True)
class HatchSensorEntityDescription(SensorEntityDescription):
    """Class to describe a Hatch sensor entity."""


SENSOR_DESCRIPTIONS: list[HatchSensorEntityDescription] = [
    HatchSensorEntityDescription(
        key="active_program_name",
        name="Active Program",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    HatchSensorEntityDescription(
        key="battery_level",
        name="Battery Level",
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=PERCENTAGE,
    ),
    HatchSensorEntityDescription(
        key="signal_strength",
        name="Signal Strength",
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up a Hatch sensor entity based on a config entry."""
    entry = hass.data[DOMAIN][config_entry.entry_id]
    devices = entry[DEVICES]
    entities: list[HatchSensorEntity] = []

    for device in devices:
        entities.extend(
            HatchSensorEntity(
                device=device,
                entity_description=description,
            )
            for description in SENSOR_DESCRIPTIONS
            if hasattr(device, description.key)
        )
    entry[ENTITIES].extend(entities)

    async_add_entities(entities)


class HatchSensorEntity(HatchEntity, SensorEntity):
    """Representation of a Hatch sensor entity."""

    entity_description: HatchSensorEntityDescription

    @property
    def native_value(self) -> StateType | date | datetime:
        """Native value."""
        return getattr(self.device, self.entity_description.key)
