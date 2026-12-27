"""Batteries, date and result of the last reading."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SerrureConfigEntry
from .const import BATTERIES
from .entity import SerrureEntity
from .reader import RESULTS, SerrureReader


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SerrureConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    reader = entry.runtime_data
    async_add_entities(
        [
            *(BatterySensor(reader, name) for name in BATTERIES),
            LastReadSensor(reader, "derniere_lecture"),
            ResultSensor(reader, "resultat"),
        ]
    )


class BatterySensor(SerrureEntity, RestoreSensor):
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, reader: SerrureReader, name: str) -> None:
        super().__init__(reader, f"batterie_{name}")
        self._name_key = name
        self._restored = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if data := await self.async_get_last_sensor_data():
            self._restored = data.native_value

    @property
    def native_value(self):
        return self.reader.values.get(self._name_key, self._restored)


class LastReadSensor(SerrureEntity, RestoreSensor):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    _restored: datetime | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if data := await self.async_get_last_sensor_data():
            self._restored = data.native_value

    @property
    def native_value(self) -> datetime | None:
        return self.reader.last_read or self._restored


class ResultSensor(SerrureEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_icon = "mdi:bluetooth"
    _attr_options = RESULTS

    @property
    def native_value(self) -> str:
        return self.reader.result
