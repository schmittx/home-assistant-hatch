"""Hatch API."""

from __future__ import annotations

import logging
from typing import Any

from .const import (
    CLOCK_FORMAT_24H,
    CLOCK_FORMAT_OFF_12H,
    CLOCK_FORMAT_OFF_24H,
    CLOCK_FORMAT_ON,
    CLOCK_FORMAT_ON_12H,
    CLOCK_FORMAT_ON_24H,
    REST_PLUS_TRACKS,
    TIMEZONE_MAP,
)
from .device import Color, Device
from .util import api_to_color, api_to_pct, color_to_api, pct_to_api, save_response

_LOGGER = logging.getLogger(__name__)


class Audio:
    """Audio."""

    def __init__(self, state: dict) -> None:
        """Initialize."""
        self.track = state.get("t")
        self.api_volume = state.get("v")
        self.volume = api_to_pct(self.api_volume)
        self.name = str(REST_PLUS_TRACKS[self.track]) if self.track else None
        self.image = f"rest_plus/{self.track}" if self.name else None
        self.list = list(REST_PLUS_TRACKS.values())[1:]


class Clock:
    """Clock."""

    def __init__(self, state: dict[str, Any]) -> None:
        """Initialize."""
        self._brightness = state.get("b")
        self.brightness = api_to_pct(self._brightness)
        self.format = state.get("f")


class Preset:
    """Preset."""

    def __init__(self, index: str, state: dict[str, Any]) -> None:
        """Initialize."""
        self.index = int(index)
        self.audio = Audio(state.get("a", {}))
        self.color = Color(state.get("c", {}))
        self.favorite = state.get("f")
        self.is_favorite = bool(self.favorite in [128, 192])
        self.is_enabled = bool(self.favorite == 192)


class Program:
    """Program."""

    def __init__(self, index: str, state: dict) -> None:
        """Initialize."""
        self.index = int(index)
        self.audio = Audio(state.get("a", {}))
        self.color = Color(state.get("c", {}))
        self.name = state.get("n")
        self.favorite = state.get("f")
        self.is_favorite = bool(self.favorite)
        self.is_enabled = bool(self.favorite == 192)


class State:
    """State."""

    def __init__(self, state: dict) -> None:
        """Initialize."""
        self.audio = Audio(state.get("a", {}))
        self.clock = Clock(state.get("clock", {}))
        self.color = Color(state.get("c", {}))


class RestPlus(Device):
    """RestPlus."""

    def _update_local_state(self, state) -> None:
        _LOGGER.debug("[%s] Updating API state: %s", self.info.name, state)
        self.previous_state = State(state=self.state)
        self.state = self._merge_state(current=self.state, update=state)
        if self.info and self.info.name:
            save_response(self.state, self.info.name, self.save_response_enabled)
        self.publish_updates()

    @property
    def is_device_on(self) -> bool:
        """Is device on."""
        return bool(self.state.get("isPowered"))

    @is_device_on.setter
    def is_device_on(self, power: bool) -> None:
        self._update(
            {
                "isPowered": bool(power),
            }
        )

    @property
    def clock(self) -> Clock:
        """Clock."""
        return Clock(self.state.get("clock", {}))

    def _set_clock(
        self, brightness: int | None = None, format: int | None = None
    ) -> None:
        data = {}
        if brightness is not None:
            data["b"] = pct_to_api(brightness)
        if format is not None:
            data["f"] = format
        if not data:
            data = {
                "b": pct_to_api(self.previous_state.clock.brightness),
                "f": self.previous_state.clock.format,
            }

        self._update(
            {
                "clock": data,
            }
        )
        _LOGGER.debug("[%s] Set clock state: %s", self.info.name, data)

    def _get_clock_format(
        self, clock_enabled: bool | None = None, clock_24hr_time: bool | None = None
    ) -> int:
        clock_format = self.clock.format
        if clock_enabled is None:
            clock_enabled = self.clock_enabled
        if clock_24hr_time is None:
            clock_24hr_time = self.clock_24hr_time
        if clock_enabled:
            if clock_24hr_time:
                clock_format = CLOCK_FORMAT_ON_24H
            clock_format = CLOCK_FORMAT_ON_12H
        else:
            if clock_24hr_time:
                clock_format = CLOCK_FORMAT_OFF_24H
            clock_format = CLOCK_FORMAT_OFF_12H
        if clock_format == self.clock.format:
            _LOGGER.debug(
                "[%s] Clock format was not changed from current state: %s",
                self.info.name,
                clock_format,
            )
        return clock_format

    @property
    def clock_brightness(self) -> int | None:
        """Clock brightness."""
        return self.clock.brightness

    @clock_brightness.setter
    def clock_brightness(self, value: int) -> None:
        self._set_clock(brightness=value)

    @property
    def clock_enabled(self) -> bool:
        """Clock enabled."""
        return bool(self.clock.format in CLOCK_FORMAT_ON)

    @clock_enabled.setter
    def clock_enabled(self, value: bool) -> None:
        self._set_clock(format=self._get_clock_format(clock_enabled=value))

    @property
    def clock_24hr_time(self) -> bool:
        """Clock 24hr time."""
        return bool(self.clock.format in CLOCK_FORMAT_24H)

    @clock_24hr_time.setter
    def clock_24hr_time(self, value: bool) -> None:
        self._set_clock(format=self._get_clock_format(clock_24hr_time=value))

    @property
    def sound_machine(self) -> bool:
        """Sound machine."""
        return True

    @property
    def audio(self) -> Audio:
        """Audio."""
        return Audio(self.state.get("a", {}))

    @property
    def is_audio_on(self) -> bool:
        """Is audio on."""
        return all(
            [
                self.is_device_on,
                self.audio.track,
                self.audio.volume,
            ]
        )

    def set_audio(self, track: str | None = None, volume: int | None = None) -> None:
        """Set audio."""
        data = {}
        if track is not None:
            data["t"] = list(REST_PLUS_TRACKS.keys())[
                list(REST_PLUS_TRACKS.values()).index(track)
            ]
        if volume is not None:
            data["v"] = pct_to_api(volume)
        if not data:
            data = {
                "t": self.previous_state.audio.track,
                "v": pct_to_api(self.previous_state.audio.volume),
            }

        self._update(
            {
                "isPowered": True,
                "activePresetIndex": 0,
                "a": data,
            }
        )
        _LOGGER.debug("[%s] Set audio state: %s", self.info.name, data)

    def set_audio_volume(self, volume: int) -> None:
        """Set audio volume."""
        self.set_audio(volume=volume)

    def set_audio_track(self, track: str) -> None:
        """Set audio track."""
        self.set_audio(track=track)

    def turn_on_audio(self) -> None:
        """Turn on audio."""
        self.set_audio()

    def turn_off_audio(self) -> None:
        """Turn off audio."""
        self.set_audio_track("None")

    @property
    def battery_level(self) -> str | None:
        """Battery level."""
        return self.state.get("deviceInfo", {}).get("b")

    @property
    def nightlight(self) -> bool:
        """Nightlight."""
        return True

    @property
    def color(self) -> Color:
        """Color."""
        return Color(self.state.get("c", {}))

    @property
    def is_light_on(self) -> bool:
        """Is light on."""
        return all(
            [
                bool(self.color.intensity),
                any(
                    [
                        bool(self.color.red),
                        bool(self.color.green),
                        bool(self.color.blue),
                        self.color.white,
                        self.color.rainbow,
                    ]
                ),
            ]
        )

    def set_color(
        self,
        red: int | None = None,
        green: int | None = None,
        blue: int | None = None,
        intensity: int | None = None,
        white: bool | None = None,
        rainbow: bool | None = None,
    ):
        """Set color."""
        data = {}
        if red is not None:
            data["r"] = color_to_api(red)
        if green is not None:
            data["g"] = color_to_api(green)
        if blue is not None:
            data["b"] = color_to_api(blue)
        if intensity is not None:
            data["i"] = color_to_api(intensity)
        if white is not None:
            data["W"] = bool(white)
        if rainbow is not None:
            data["R"] = bool(rainbow)
        if not data:
            data = {
                "r": color_to_api(self.previous_state.color.red),
                "g": color_to_api(self.previous_state.color.green),
                "b": color_to_api(self.previous_state.color.blue),
                "i": color_to_api(self.previous_state.color.intensity),
                "W": self.previous_state.color.white,
                "R": self.previous_state.color.rainbow,
            }
        self._update(
            {
                "isPowered": True,
                "activePresetIndex": 0,
                "c": data,
            }
        )

    def turn_on_light(self, red, green, blue, intensity, white, rainbow) -> None:
        """Turn on light."""
        self.set_color(
            red=red,
            green=green,
            blue=blue,
            intensity=intensity,
            white=white,
            rainbow=rainbow,
        )

    def turn_off_light(self) -> None:
        """Turn off light."""
        self.set_color(
            red=0,
            green=0,
            blue=0,
            white=False,
            rainbow=False,
        )

    @property
    def presets(self) -> list[Preset]:
        """Presets."""
        return [
            Preset(index, state)
            for index, state in self.state.get("presets", {}).items()
        ]

    @property
    def active_preset_index(self) -> int | None:
        """Active preset index."""
        return self.state.get("activePresetIndex")

    def is_preset_active(self, index: int) -> bool:
        """Is preset active."""
        return bool(self.active_preset_index == index)

    def enable_preset(self, preset: Preset, enabled: bool) -> None:
        """Enable preset."""
        preset_format = 192 if enabled else 128
        self._update(
            {
                "presets": {
                    str(preset.index): {
                        "f": preset_format,
                    }
                }
            }
        )

    def set_preset(self, preset: Preset) -> None:
        """Set preset."""
        self._update(
            {
                "isPowered": True,
                "activePresetIndex": preset.index,
                "a": {
                    "t": preset.audio.track,
                    "v": preset.audio.api_volume,
                },
                "c": {
                    "r": preset.color.api_red,
                    "g": preset.color.api_green,
                    "b": preset.color.api_blue,
                    "i": preset.color.api_intensity,
                    "W": preset.color.white,
                    "R": preset.color.rainbow,
                },
            }
        )

    @property
    def programs(self) -> list[Program]:
        """Programs."""
        return [
            Program(index, state)
            for index, state in self.state.get("programs", {}).items()
        ]

    @property
    def active_program_index(self) -> int | None:
        """Active program index."""
        return self.state.get("activeProgramIndex")

    def is_program_active(self, index: int) -> bool:
        """Is program active."""
        return bool(self.active_program_index == index)

    @property
    def active_program_name(self) -> str:
        """Active program name."""
        for program in self.programs:
            if self.is_program_active(program.index) and program.name:
                return program.name
        return "none"

    def enable_program(self, program: Program, enabled: bool) -> None:
        """Enable program."""
        program_format = 192 if enabled else 128
        self._update(
            {
                "programs": {
                    str(program.index): {
                        "f": program_format,
                    }
                }
            }
        )

    @property
    def signal_strength(self) -> int | None:
        """Signal strength."""
        return self.state.get("rssi")

    @property
    def timezone(self) -> str:
        """Timezone."""
        if timezone := self.state.get("timezone"):
            return TIMEZONE_MAP.get(timezone, "unknown")
        return "unknown"

    @property
    def timezone_options(self) -> list[str]:
        """Timezone options."""
        return list(TIMEZONE_MAP.values())

    @timezone.setter
    def timezone(self, timezone: str) -> None:
        """Set timezone."""
        if timezone not in list(TIMEZONE_MAP.values()):
            return
        self._update(
            {
                "timezone": list(TIMEZONE_MAP.keys())[
                    self.timezone_options.index(timezone)
                ],
            }
        )
        _LOGGER.debug("[%s] Set timezone: %s", self.info.name, timezone)
