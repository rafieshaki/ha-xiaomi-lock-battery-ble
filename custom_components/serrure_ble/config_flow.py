"""Setup: the key is requested from the Xiaomi account through Miot."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .cloud import KeyUnavailable, fetch_key
from .const import CONF_LOCK_ENTITY, CONF_LTMK, DOMAIN
from .protocol import decrypt_ltmk

PIN_SCHEMA = vol.Schema(
    {
        vol.Required("pin"): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        )
    }
)


def lock_schema(default: str | None = None) -> vol.Schema:
    """Optional lock entity that triggers the automatic reading."""
    return vol.Schema(
        {
            vol.Optional(
                CONF_LOCK_ENTITY, description={"suggested_value": default}
            ): EntitySelector(EntitySelectorConfig(domain="lock"))
        }
    )


class SerrureConfigFlow(ConfigFlow, domain=DOMAIN):
    """Setup form."""

    VERSION = 1

    def __init__(self) -> None:
        self._found: tuple[str, str, int] | None = None
        self._lock_entity: str | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return SerrureOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._lock_entity = user_input.get(CONF_LOCK_ENTITY)
            try:
                self._found = await fetch_key(self.hass)
            except KeyUnavailable as err:
                errors["base"] = err.reason
            else:
                if self._found[2] == 1:
                    return await self.async_step_pin()
                return await self._finish(None, "user", lock_schema(self._lock_entity))
        return self.async_show_form(
            step_id="user", data_schema=lock_schema(self._lock_entity), errors=errors
        )

    async def async_step_pin(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is None:
            return self.async_show_form(step_id="pin", data_schema=PIN_SCHEMA)
        return await self._finish(user_input["pin"], "pin", PIN_SCHEMA)

    async def _finish(
        self, pin: str | None, step: str, schema: vol.Schema
    ) -> ConfigFlowResult:
        assert self._found is not None
        address, key_hex, encrypt_type = self._found
        try:
            ltmk = decrypt_ltmk(encrypt_type, key_hex, pin)
        except ValueError:
            return self.async_show_form(
                step_id=step, data_schema=schema, errors={"base": "bad_key"}
            )
        await self.async_set_unique_id(address)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title="Xiaomi lock (Bluetooth)",
            data={CONF_ADDRESS: address, CONF_LTMK: ltmk.hex()},
            options={CONF_LOCK_ENTITY: self._lock_entity} if self._lock_entity else {},
        )


class SerrureOptionsFlow(OptionsFlow):
    """Change the lock entity that triggers the reading."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=lock_schema(self.config_entry.options.get(CONF_LOCK_ENTITY)),
        )
