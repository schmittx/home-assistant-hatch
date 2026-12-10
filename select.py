"""Support for Hatch select entities."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HatchEntity
from .const import DEVICES, DOMAIN, ENTITIES


@dataclass(frozen=True)
class HatchSelectEntityDescription(SelectEntityDescription):
    """Class to describe a Hatch select entity."""

    options_key: str | None = None
    entity_category: EntityCategory | None = EntityCategory.CONFIG
    translation_key: str | None = "all"


SELECT_DESCRIPTIONS: list[HatchSelectEntityDescription] = [
    HatchSelectEntityDescription(
        key="timezone",
        name="Timezone",
        options_key="timezone_options",
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up a Hatch select entity based on a config entry."""
    entry = hass.data[DOMAIN][config_entry.entry_id]
    devices = entry[DEVICES]
    entities: list[HatchSelectEntity] = []

    for device in devices:
        entities.extend(
            HatchSelectEntity(
                device=device,
                entity_description=description,
            )
            for description in SELECT_DESCRIPTIONS
            if hasattr(device, description.key)
        )
    entry[ENTITIES].extend(entities)

    async_add_entities(entities)


class HatchSelectEntity(SelectEntity, HatchEntity):
    """Representation of a Hatch select entity."""

    entity_description: HatchSelectEntityDescription

    @property
    def options(self) -> list[str]:
        """Return a set of selectable options."""
        if options_key := self.entity_description.options_key:
            return getattr(self.device, options_key)
        return []

    @property
    def current_option(self) -> str | None:
        """Return the selected entity option to represent the entity state."""
        return getattr(self.device, self.entity_description.key)

    def select_option(self, option: str) -> None:
        """Change the selected option."""
        setattr(self.device, self.entity_description.key, option)
