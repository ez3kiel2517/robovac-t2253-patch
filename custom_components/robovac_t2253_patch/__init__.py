"""Apply the T2253 pause/resume and return-home fix to the installed RoboVac integration."""

from __future__ import annotations

import logging
import os
from pathlib import Path

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)
DOMAIN = "robovac_t2253_patch"

HELPER_MARKER = "_is_t2253_paused"
VACUUM_METHOD_ANCHOR = '''        if not self._supports_command_value(RobovacCommand.MODE, mode):
            raise HomeAssistantError(f"{self.model_code} does not support mode {mode}")

        return {
            self.get_dps_code("MODE"): self.vacuum.getRoboVacCommandValue(RobovacCommand.MODE, mode)
        }

    # ------------------------------------------------------------------'''

VACUUM_METHOD_REPLACEMENT = '''        if not self._supports_command_value(RobovacCommand.MODE, mode):
            raise HomeAssistantError(f"{self.model_code} does not support mode {mode}")

        return {
            self.get_dps_code("MODE"): self.vacuum.getRoboVacCommandValue(RobovacCommand.MODE, mode)
        }

    def _is_t2253_paused(self) -> bool:
        """Return whether a T2253 reports the paused sub-state on DP122."""
        if self.model_code != "T2253" or self.tuyastatus is None:
            return False

        raw_continue_state = self.tuyastatus.get("122")
        return (
            isinstance(raw_continue_state, str)
            and raw_continue_state.casefold() == "pause"
        )

    # ------------------------------------------------------------------'''

START_ANCHOR = '''        if not payload:
            _LOGGER.error("%s does not declare a start command", self.model_code)
            return

        await self.vacuum.async_set(payload)'''

START_REPLACEMENT = '''        if not payload:
            _LOGGER.error("%s does not declare a start command", self.model_code)
            return

        # T2253 acknowledges MODE/START_PAUSE while paused but stays in standby.
        # DP122 must transition from "Pause" to "Continue" to resume cleaning.
        if self._is_t2253_paused():
            payload["122"] = "Continue"

        await self.vacuum.async_set(payload)'''

RETURN_ANCHOR = '''        RobovacCommand.RETURN_HOME: {
            "code": 101,
        },'''

RETURN_REPLACEMENT = '''        RobovacCommand.RETURN_HOME: {
            "code": 101,
            "values": {"return": True},
        },'''


def _replace_once(text: str, old: str, new: str, label: str) -> str:
    """Replace one exact occurrence, refusing ambiguous matches."""
    count = text.count(old)
    if count != 1:
        raise ValueError(f"Expected exactly one {label} anchor, found {count}")
    return text.replace(old, new, 1)


def _write_atomic(path: Path, text: str) -> None:
    """Write a file atomically."""
    backup = path.with_name(path.name + ".pre_t2253_fix")
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    temp_path = path.with_name(path.name + ".t2253_tmp")
    temp_path.write_text(text, encoding="utf-8")
    os.replace(temp_path, path)


def _patch_file(path: Path, patches: list[tuple[str, str, str]], marker: str) -> bool:
    """Apply text patches to a file if they are not already present."""
    text = path.read_text(encoding="utf-8")
    if marker in text:
        _LOGGER.info("RoboVac T2253 patch already present in %s", path)
        return False

    patched = text
    for old, new, label in patches:
        patched = _replace_once(patched, old, new, label)

    _write_atomic(path, patched)
    _LOGGER.info("Applied RoboVac T2253 patch to %s", path)
    return True


def _apply_patch(config_dir: str) -> None:
    """Patch the installed robovac integration source files."""
    root = Path(config_dir) / "custom_components" / "robovac"
    vacuum_path = root / "vacuum.py"
    model_path = root / "vacuums" / "T2253.py"

    if not vacuum_path.exists() or not model_path.exists():
        raise FileNotFoundError(
            f"Installed robovac integration not found under {root}"
        )

    changed_vacuum = _patch_file(
        vacuum_path,
        [
            (VACUUM_METHOD_ANCHOR, VACUUM_METHOD_REPLACEMENT, "T2253 pause helper"),
            (START_ANCHOR, START_REPLACEMENT, "T2253 resume payload"),
        ],
        HELPER_MARKER,
    )
    changed_model = _patch_file(
        model_path,
        [(RETURN_ANCHOR, RETURN_REPLACEMENT, "T2253 return-home boolean")],
        '"values": {"return": True}',
    )

    if not changed_vacuum and not changed_model:
        _LOGGER.info("RoboVac T2253 patch already applied")
    else:
        _LOGGER.warning(
            "RoboVac T2253 patch applied; restart Home Assistant to load the patched files"
        )


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Apply the patch when the helper integration is set up."""
    try:
        await hass.async_add_executor_job(_apply_patch, hass.config.path())
    except Exception:  # noqa: BLE001
        _LOGGER.exception("Failed to apply RoboVac T2253 patch")
        return False
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload the helper integration."""
    return True
