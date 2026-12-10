"""Hatch API."""

from __future__ import annotations

import logging

from .const import REST_MINI_TRACKS
from .device import Device
from .util import api_to_pct, pct_to_api, save_response

_LOGGER = logging.getLogger(__name__)


class Audio:
    """Audio."""

    def __init__(self, state: dict) -> None:
        """Initialize."""
        self.playing = state.get("playing")
        self.track = state.get("sound", {}).get("id")
        self._volume = state.get("sound", {}).get("v")
        self.volume = api_to_pct(self._volume)
        self.name = str(REST_MINI_TRACKS[self.track]) if self.track else None
        self.image = f"rest_mini/{self.track}" if self.name != "Heartbeat" else None
        self.list = list(REST_MINI_TRACKS.values())[1:]


class State:
    """State."""

    def __init__(self, state: dict) -> None:
        """Initialize."""
        self.audio = Audio(state.get("current", {}))


class RestMini(Device):
    """RestMini."""

    def _update_local_state(self, state):
        _LOGGER.debug("[%s] Updating API state: %s", self.info.name, state)
        self.previous_state = State(state=self.state)
        self.state = self._merge_state(current=self.state, update=state)
        if self.info and self.info.name:
            save_response(self.state, self.info.name, self.save_response_enabled)
        self.publish_updates()

    @property
    def sound_machine(self):
        """Sound machine."""
        return True

    @property
    def audio(self):
        """Audio."""
        return Audio(self.state.get("current", {}))

    @property
    def is_audio_on(self) -> bool:
        """Is audio one."""
        return bool(self.audio.playing == "remote")

    def set_audio(
        self, playing: bool = True, track: str | None = None, volume: int | None = None
    ):
        """Set audio."""
        data, sound = {}, {}
        if playing is not None:
            data["playing"] = "remote" if playing else "none"
        if track is not None:
            sound["id"] = list(REST_MINI_TRACKS.keys())[
                list(REST_MINI_TRACKS.values()).index(track)
            ]
        if volume is not None:
            sound["v"] = pct_to_api(volume)
        if not data and not sound:
            data["playing"] = (self.previous_state.audio.playing,)
            sound = {
                "id": self.previous_state.audio.track,
                "v": pct_to_api(self.previous_state.audio.volume),
            }
        data["sound"] = sound

        self._update(
            {
                "current": data,
            }
        )
        _LOGGER.debug("[%s] Set audio state: %s", self.info.name, data)

    def set_audio_volume(self, volume: int):
        """Set audio volume."""
        self.set_audio(volume=volume)

    def set_audio_track(self, track: str):
        """Set audio track."""
        self.set_audio(track=track)

    def turn_on_audio(self):
        """Turn on audio."""
        self.set_audio(playing=True)

    def turn_off_audio(self):
        """Turn off audio."""
        self.set_audio(playing=False)
