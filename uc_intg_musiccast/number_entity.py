"""
MusicCast number entities for bass and treble.

:copyright: (c) 2025 by Meir Miyara.
:license: MPL-2.0, see LICENSE for more details.
"""

import logging
from typing import Any

from ucapi import StatusCodes, number
from ucapi_framework import NumberEntity

from uc_intg_musiccast.config import MusicCastConfig
from uc_intg_musiccast.device import MusicCastDevice

_LOG = logging.getLogger(__name__)


class ToneNumber(NumberEntity):
    """Bass or treble level."""

    def __init__(self, device_config: MusicCastConfig, device: MusicCastDevice, which: str) -> None:
        self._device = device
        self._which = which
        limits = device.tone_range or {"min": -12, "max": 12, "step": 1}
        self._min = limits["min"]
        self._max = limits["max"]
        self._step = limits["step"]
        super().__init__(
            f"number.{device_config.identifier}.{which}",
            f"{device_config.name} {which.title()}",
            [],
            {number.Attributes.STATE: number.States.UNKNOWN, number.Attributes.VALUE: None},
            options={
                number.Options.MIN: self._min,
                number.Options.MAX: self._max,
                number.Options.STEP: self._step,
                number.Options.DECIMALS: 0,
                number.Options.DISPLAY_MODE: number.DisplayMode.SLIDER,
            },
            cmd_handler=self._handle_command,
        )
        self.subscribe_to_device(device)

    def _current(self) -> int:
        return self._device.bass if self._which == "bass" else self._device.treble

    async def sync_state(self) -> None:
        if self._device.state == "UNAVAILABLE":
            self.update({number.Attributes.STATE: number.States.UNAVAILABLE})
            return
        self.update({
            number.Attributes.STATE: number.States.ON,
            number.Attributes.VALUE: self._current(),
        })

    async def _handle_command(
        self, entity: Any, cmd_id: str, params: dict[str, Any] | None = None
    ) -> StatusCodes:
        params = params or {}
        try:
            step = float(params.get("step") or self._step)
            if cmd_id == number.Commands.SET_VALUE and "value" in params:
                target = float(params["value"])
            elif cmd_id == number.Commands.INCREMENT:
                target = self._current() + step
            elif cmd_id == number.Commands.DECREMENT:
                target = self._current() - step
            else:
                return StatusCodes.NOT_IMPLEMENTED
        except (TypeError, ValueError):
            return StatusCodes.BAD_REQUEST

        target = max(self._min, min(self._max, target))
        value = int(self._min + round((target - self._min) / self._step) * self._step)
        value = max(self._min, min(self._max, value))
        try:
            await self._device.set_tone(**{self._which: value})
            return StatusCodes.OK
        except Exception as err:
            _LOG.error("[%s] Number command %s failed: %s", entity.id, cmd_id, err)
            return StatusCodes.SERVER_ERROR


def create_numbers(config: MusicCastConfig, device: MusicCastDevice) -> list:
    if device.tone_range is None:
        return []
    return [ToneNumber(config, device, "bass"), ToneNumber(config, device, "treble")]
