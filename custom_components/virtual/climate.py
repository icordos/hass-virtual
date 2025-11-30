"""Support for a virtual climate (thermostat) entity."""

from __future__ import annotations

import logging
from typing import Any, Callable

import voluptuous as vol

import homeassistant.helpers.config_validation as cv
from homeassistant.components.climate import (
    ATTR_CURRENT_TEMPERATURE,
    ATTR_HVAC_MODE,
    ATTR_TEMPERATURE,
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform, STATE_OFF

try:
    from homeassistant.const import TEMP_CELSIUS
except ImportError:  # old HA versions
    TEMP_CELSIUS = "°C"
from homeassistant.core import HomeAssistant
from homeassistant.helpers.config_validation import PLATFORM_SCHEMA
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from . import get_entity_configs
from .const import *
from .entity import VirtualEntity, virtual_schema

_LOGGER = logging.getLogger(__name__)

DEPENDENCIES = [COMPONENT_DOMAIN]

CONF_INITIAL_HVAC_MODE = "initial_hvac_mode"
CONF_INITIAL_TEMPERATURE = "initial_temperature"
CONF_INITIAL_CURRENT_TEMPERATURE = "initial_current_temperature"
CONF_TARGET_TEMP_STEP = "target_temp_step"
CONF_HVAC_MODES = "hvac_modes"
CONF_MIN_TEMP = "min_temp"
CONF_MAX_TEMP = "max_temp"
ATTR_CURRENT_TEMPERATURE = "current_temperature"

HVAC_MODE_NAMES = [mode.value for mode in HVACMode]

DEFAULT_HVAC_MODE = HVACMode.OFF.value
DEFAULT_INITIAL_TEMPERATURE = 21.0
DEFAULT_INITIAL_CURRENT_TEMPERATURE = 21.0
DEFAULT_MIN_TEMP = 7.0
DEFAULT_MAX_TEMP = 35.0
DEFAULT_TARGET_STEP = 0.5
DEFAULT_HVAC_MODES = [HVACMode.OFF.value, HVACMode.HEAT.value, HVACMode.COOL.value]

BASE_SCHEMA = virtual_schema(STATE_OFF, {
    vol.Optional(CONF_INITIAL_HVAC_MODE, default=DEFAULT_HVAC_MODE): vol.In(HVAC_MODE_NAMES),
    vol.Optional(CONF_INITIAL_TEMPERATURE, default=DEFAULT_INITIAL_TEMPERATURE): vol.Coerce(float),
    vol.Optional(CONF_INITIAL_CURRENT_TEMPERATURE, default=DEFAULT_INITIAL_CURRENT_TEMPERATURE): vol.Coerce(float),
    vol.Optional(CONF_MIN_TEMP, default=DEFAULT_MIN_TEMP): vol.Coerce(float),
    vol.Optional(CONF_MAX_TEMP, default=DEFAULT_MAX_TEMP): vol.Coerce(float),
    vol.Optional(CONF_TARGET_TEMP_STEP, default=DEFAULT_TARGET_STEP): vol.All(vol.Coerce(float), vol.Range(min=0.1)),
    vol.Optional(CONF_HVAC_MODES, default=DEFAULT_HVAC_MODES): vol.All(cv.ensure_list, [vol.In(HVAC_MODE_NAMES)]),
})

PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend(BASE_SCHEMA)
CLIMATE_SCHEMA = vol.Schema(BASE_SCHEMA)


async def async_setup_platform(
        hass: HomeAssistant,
        config: ConfigType,
        async_add_entities: AddEntitiesCallback,
        _discovery_info: DiscoveryInfoType | None = None,
) -> None:
    if hass.data[COMPONENT_CONFIG].get(CONF_YAML_CONFIG, False):
        climates = [VirtualClimate(config, True)]
        async_add_entities(climates, True)


async def async_setup_entry(
        hass: HomeAssistant,
        entry: ConfigEntry,
        async_add_entities: Callable[[list], None],
) -> None:
    entities = []
    for entity in get_entity_configs(hass, entry.data[ATTR_GROUP_NAME], Platform.CLIMATE.value):
        entity = CLIMATE_SCHEMA(entity)
        entities.append(VirtualClimate(entity, False))
    async_add_entities(entities)


class VirtualClimate(VirtualEntity, ClimateEntity):
    """Representation of a Virtual thermostat."""

    _attr_temperature_unit = TEMP_CELSIUS
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE

    def __init__(self, config, old_style: bool):
        super().__init__(config, Platform.CLIMATE.value, old_style)

        hvac_modes = config.get(CONF_HVAC_MODES)
        self._attr_hvac_modes = [HVACMode(mode) if not isinstance(mode, HVACMode) else mode for mode in hvac_modes]
        self._min_temp = config.get(CONF_MIN_TEMP)
        self._max_temp = config.get(CONF_MAX_TEMP)
        self._target_step = config.get(CONF_TARGET_TEMP_STEP)
        self._attr_target_temperature_step = self._target_step

    def _create_state(self, config):
        super()._create_state(config)

        self._attr_hvac_mode = HVACMode(config.get(CONF_INITIAL_HVAC_MODE))
        self._attr_state = self._attr_hvac_mode.value
        self._attr_target_temperature = config.get(CONF_INITIAL_TEMPERATURE)
        self._attr_current_temperature = config.get(CONF_INITIAL_CURRENT_TEMPERATURE)
        _LOGGER.debug(
            "[%s] create_state hvac=%s target=%.2f current=%.2f",
            self.name,
            self._attr_hvac_mode,
            self._attr_target_temperature,
            self._attr_current_temperature,
        )

    def _restore_state(self, state, config):
        super()._restore_state(state, config)

        hvac_state = state.attributes.get(ATTR_HVAC_MODE, config.get(CONF_INITIAL_HVAC_MODE))
        self._attr_hvac_mode = HVACMode(hvac_state)
        self._attr_state = self._attr_hvac_mode.value
        self._attr_target_temperature = state.attributes.get(ATTR_TEMPERATURE, config.get(CONF_INITIAL_TEMPERATURE))
        self._attr_current_temperature = state.attributes.get(ATTR_CURRENT_TEMPERATURE, config.get(CONF_INITIAL_CURRENT_TEMPERATURE))
        _LOGGER.debug(
            "[%s] restore_state hvac=%s target=%.2f current=%.2f",
            self.name,
            self._attr_hvac_mode,
            self._attr_target_temperature,
            self._attr_current_temperature,
        )

    def _update_attributes(self):
        super()._update_attributes()
        self._attr_extra_state_attributes.update({
            ATTR_HVAC_MODE: self._attr_hvac_mode,
        })

    @property
    def min_temp(self) -> float:
        return self._min_temp

    @property
    def max_temp(self) -> float:
        return self._max_temp

    async def async_set_hvac_mode(self, hvac_mode: HVACMode | str) -> None:
        hvac_mode = HVACMode(hvac_mode)
        if hvac_mode not in self._attr_hvac_modes:
            raise ValueError(f"Unsupported hvac mode {hvac_mode}")
        self._attr_hvac_mode = hvac_mode
        self._attr_state = hvac_mode.value
        _LOGGER.debug("[%s] set_hvac_mode -> %s", self.name, hvac_mode)
        self._write_state()

    async def async_set_temperature(self, **kwargs: Any) -> None:
        temperature = kwargs.get(ATTR_TEMPERATURE) or kwargs.get(CONF_INITIAL_TEMPERATURE)
        if temperature is None:
            raise ValueError("Missing temperature")
        temperature = float(temperature)
        temperature = max(self._min_temp, min(self._max_temp, temperature))
        self._attr_target_temperature = temperature
        _LOGGER.debug(
            "[%s] set_temperature -> %.2f hvac=%s",
            self.name,
            self._attr_target_temperature,
            kwargs.get(ATTR_HVAC_MODE, self._attr_hvac_mode),
        )
        if ATTR_HVAC_MODE in kwargs:
            await self.async_set_hvac_mode(kwargs[ATTR_HVAC_MODE])
        else:
            self._write_state()

    def _write_state(self):
        self._update_attributes()
        self.async_schedule_update_ha_state()
