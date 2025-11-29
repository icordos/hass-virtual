"""
Support for a virtual speaker entity.
"""

from __future__ import annotations

import logging
from typing import Any, Callable

import voluptuous as vol

import homeassistant.helpers.config_validation as cv

try:
    from homeassistant.components.speaker import (  # type: ignore[attr-defined]
        DOMAIN as PLATFORM_DOMAIN,
        SpeakerEntity,
        SpeakerEntityFeature,
    )
    _FEATURE_MEMBERS = SpeakerEntityFeature.__members__
except ImportError:  # pragma: no cover - compatibility with older Home Assistant
    from homeassistant.components.media_player import (
        DOMAIN as MEDIA_PLAYER_DOMAIN,
        MediaPlayerEntity as SpeakerEntity,
        MediaPlayerEntityFeature as SpeakerEntityFeature,
    )

    PLATFORM_DOMAIN = MEDIA_PLAYER_DOMAIN
    _FEATURE_MEMBERS = None
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_ON, STATE_OFF
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.config_validation import PLATFORM_SCHEMA
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from . import get_entity_configs
from .const import *
from .entity import VirtualEntity, virtual_schema


_LOGGER = logging.getLogger(__name__)

DEPENDENCIES = [COMPONENT_DOMAIN]

CONF_INITIAL_VOLUME = "initial_volume"
CONF_INITIAL_MUTED = "initial_muted"
CONF_VOLUME_STEP = "volume_step"
CONF_SUPPORT_VOLUME_SET = "support_volume_set"
CONF_SUPPORT_VOLUME_STEP = "support_volume_step"
CONF_SUPPORT_MUTE = "support_mute"

ATTR_VOLUME_LEVEL = "volume_level"
ATTR_VOLUME_STEP = "volume_step"
ATTR_VOLUME_MUTED = "volume_muted"

DEFAULT_SPEAKER_VALUE = "off"
DEFAULT_INITIAL_VOLUME = 0.4
DEFAULT_INITIAL_MUTED = False
DEFAULT_VOLUME_STEP = 0.05
DEFAULT_SUPPORT_VOLUME_SET = True
DEFAULT_SUPPORT_VOLUME_STEP = True
DEFAULT_SUPPORT_MUTE = True
MIN_VOLUME_STEP = 0.01
MAX_VOLUME_STEP = 1.0

BASE_SCHEMA = virtual_schema(DEFAULT_SPEAKER_VALUE, {
    vol.Optional(CONF_INITIAL_VOLUME, default=DEFAULT_INITIAL_VOLUME): vol.All(vol.Coerce(float), vol.Range(min=0, max=1)),
    vol.Optional(CONF_INITIAL_MUTED, default=DEFAULT_INITIAL_MUTED): cv.boolean,
    vol.Optional(CONF_VOLUME_STEP, default=DEFAULT_VOLUME_STEP): vol.All(vol.Coerce(float), vol.Range(min=MIN_VOLUME_STEP, max=MAX_VOLUME_STEP)),
    vol.Optional(CONF_SUPPORT_VOLUME_SET, default=DEFAULT_SUPPORT_VOLUME_SET): cv.boolean,
    vol.Optional(CONF_SUPPORT_VOLUME_STEP, default=DEFAULT_SUPPORT_VOLUME_STEP): cv.boolean,
    vol.Optional(CONF_SUPPORT_MUTE, default=DEFAULT_SUPPORT_MUTE): cv.boolean,
})

PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend(BASE_SCHEMA)

SPEAKER_SCHEMA = vol.Schema(BASE_SCHEMA)

_FEATURES = _FEATURE_MEMBERS


def _feature(*names: str) -> SpeakerEntityFeature:
    if _FEATURES is not None:
        for name in names:
            if name in _FEATURES:
                return _FEATURES[name]
    else:
        for name in names:
            if hasattr(SpeakerEntityFeature, name):
                return getattr(SpeakerEntityFeature, name)
    return SpeakerEntityFeature(0)


async def async_setup_platform(
        hass: HomeAssistant,
        config: ConfigType,
        async_add_entities: AddEntitiesCallback,
        _discovery_info: DiscoveryInfoType | None = None,
) -> None:
    if hass.data[COMPONENT_CONFIG].get(CONF_YAML_CONFIG, False):
        _LOGGER.debug("setting up old config...")

        speakers = [VirtualSpeaker(config, True)]
        async_add_entities(speakers, True)


async def async_setup_entry(
        hass: HomeAssistant,
        entry: ConfigEntry,
        async_add_entities: Callable[[list], None],
) -> None:
    _LOGGER.debug("setting up the entries...")

    entities = []
    for entity in get_entity_configs(hass, entry.data[ATTR_GROUP_NAME], PLATFORM_DOMAIN):
        entity = SPEAKER_SCHEMA(entity)
        entities.append(VirtualSpeaker(entity, False))
    async_add_entities(entities)


class VirtualSpeaker(VirtualEntity, SpeakerEntity):
    """Representation of a Virtual speaker."""

    _attr_is_volume_muted: bool
    _attr_volume_level: float
    _volume_step: float

    def __init__(self, config, old_style: bool):
        super().__init__(config, PLATFORM_DOMAIN, old_style)

        self._volume_step = config.get(CONF_VOLUME_STEP)
        self._supports_volume_set = config.get(CONF_SUPPORT_VOLUME_SET)
        self._supports_volume_step = config.get(CONF_SUPPORT_VOLUME_STEP)
        self._supports_mute = config.get(CONF_SUPPORT_MUTE)

        self._attr_supported_features = SpeakerEntityFeature(0)
        self._attr_supported_features |= _feature("TURN_ON")
        self._attr_supported_features |= _feature("TURN_OFF")
        if self._supports_volume_set:
            self._attr_supported_features |= _feature("VOLUME_SET")
        if self._supports_volume_step:
            self._attr_supported_features |= _feature("VOLUME_STEP", "VOLUME_BUTTON", "VOLUME_BUTTONS")
        if self._supports_mute:
            self._attr_supported_features |= _feature("VOLUME_MUTE", "MUTE")

        _LOGGER.info(f"VirtualSpeaker: {self.name} created")

    def _create_state(self, config):
        super()._create_state(config)

        self._attr_is_on = config.get(CONF_INITIAL_VALUE).lower() == STATE_ON
        self._attr_state = STATE_ON if self._attr_is_on else STATE_OFF
        self._attr_volume_level = config.get(CONF_INITIAL_VOLUME)
        self._attr_is_volume_muted = config.get(CONF_INITIAL_MUTED)
        self._update_attributes()

    def _restore_state(self, state, config):
        super()._restore_state(state, config)

        self._attr_is_on = state.state.lower() == STATE_ON
        self._attr_state = STATE_ON if self._attr_is_on else STATE_OFF
        self._attr_volume_level = state.attributes.get(ATTR_VOLUME_LEVEL, config.get(CONF_INITIAL_VOLUME))
        self._attr_is_volume_muted = state.attributes.get(ATTR_VOLUME_MUTED, config.get(CONF_INITIAL_MUTED))
        self._update_attributes()

    def _update_attributes(self):
        super()._update_attributes()
        self._attr_extra_state_attributes.update({
            ATTR_VOLUME_LEVEL: self._attr_volume_level,
            ATTR_VOLUME_STEP: self._volume_step,
            ATTR_VOLUME_MUTED: self._attr_is_volume_muted,
        })

    def _write_state(self):
        self._update_attributes()
        self.async_schedule_update_ha_state()

    @staticmethod
    def _clamp_volume(volume: float) -> float:
        return min(1.0, max(0.0, volume))

    async def async_turn_on(self, **kwargs: Any) -> None:
        _LOGGER.debug(f"turning {self.name} on")
        self._attr_is_on = True
        self._attr_state = STATE_ON
        self._write_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        _LOGGER.debug(f"turning {self.name} off")
        self._attr_is_on = False
        self._attr_state = STATE_OFF
        self._write_state()

    async def async_set_volume_level(self, volume: float) -> None:
        if not self._supports_volume_set:
            raise HomeAssistantError("Volume set support disabled for this speaker")
        _LOGGER.debug(f"setting {self.name} volume to {volume}")
        self._attr_volume_level = self._clamp_volume(volume)
        self._attr_is_volume_muted = False
        self._write_state()

    async def async_volume_up(self) -> None:
        if not self._supports_volume_step:
            raise HomeAssistantError("Volume step support disabled for this speaker")
        _LOGGER.debug(f"stepping {self.name} volume up")
        self._attr_volume_level = self._clamp_volume(self._attr_volume_level + self._volume_step)
        self._write_state()

    async def async_volume_down(self) -> None:
        if not self._supports_volume_step:
            raise HomeAssistantError("Volume step support disabled for this speaker")
        _LOGGER.debug(f"stepping {self.name} volume down")
        self._attr_volume_level = self._clamp_volume(self._attr_volume_level - self._volume_step)
        self._write_state()

    async def async_mute_volume(self, mute: bool) -> None:
        if not self._supports_mute:
            raise HomeAssistantError("Mute support disabled for this speaker")
        _LOGGER.debug(f"setting {self.name} mute to {mute}")
        self._attr_is_volume_muted = bool(mute)
        self._write_state()
