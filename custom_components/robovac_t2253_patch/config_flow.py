"""Config flow for the RoboVac T2253 patch helper."""

from __future__ import annotations

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from . import DOMAIN


class RobovacT2253PatchConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create a single patch-helper entry."""

    VERSION = 1

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        """Create the entry immediately."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        return self.async_create_entry(title="RoboVac T2253 Patch", data={})
