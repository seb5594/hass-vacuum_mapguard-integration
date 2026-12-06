"""Config flow for Vacuum MapGuard."""

from typing import Any

from homeassistant.components.vacuum import Segment, VacuumEntityFeature
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_ENTITY_ID
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import (
    EntityFilterSelectorConfig,
    EntitySelector,
    EntitySelectorConfig,
    ObjectSelector,
    ObjectSelectorConfig,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)
import voluptuous as vol

from .const import (
    CONF_ORIGINAL_ENTITY_ID,
    CONF_SOURCE_ID,
    CONF_START_ROOMS,
    CONF_START_ROOMS_ORDER,
    DOMAIN,
    START_ROOMS_ORDER_BASE_AT_END,
    START_ROOMS_ORDER_BASE_AT_START,
    START_ROOMS_ORDER_MANUAL,
)
from .entity_swap import VACUUM_DOMAIN, get_source, get_vacuum_entity, sorted_by_id


def _find_problem(source: er.RegistryEntry | None) -> str | None:
    """Why the picked entity can't be wrapped, as a key of the `error` translations."""
    if source is None:
        # Entities without a unique ID are not in the registry, so there is nothing to rename.
        return "no_unique_id"
    if source.platform == DOMAIN:
        return "already_wrapped"
    if not (source.supported_features or 0) & VacuumEntityFeature.CLEAN_AREA:
        return "no_clean_area"
    return None


async def _async_get_rooms(hass: HomeAssistant, entity_id: str) -> list[Segment]:
    """The rooms the vacuum reports, in the order Start cleans them without a custom order."""
    try:
        return sorted_by_id(await get_vacuum_entity(hass, entity_id).async_get_segments())
    except HomeAssistantError:
        return []


def _preset_room_ids(rooms: list[Segment], scheme: str) -> list[str]:
    """Return the room IDs in the selected preset order."""
    room_ids = [room.id for room in rooms]
    if scheme == START_ROOMS_ORDER_BASE_AT_START:
        return list(reversed(room_ids))
    return room_ids


def _room_label(room: Segment) -> str:
    """Return a readable, unique label for a room selector row."""
    return f"{room.id}. {room.name}"


def _room_order_scheme(options: dict[str, Any]) -> str:
    """Return the saved scheme, treating older custom lists as manual."""
    scheme = options.get(CONF_START_ROOMS_ORDER)
    if isinstance(scheme, str) and scheme in {
        START_ROOMS_ORDER_BASE_AT_END,
        START_ROOMS_ORDER_BASE_AT_START,
        START_ROOMS_ORDER_MANUAL,
    }:
        return scheme
    if options.get(CONF_START_ROOMS):
        return START_ROOMS_ORDER_MANUAL
    return START_ROOMS_ORDER_BASE_AT_END


def _room_ids_from_input(user_input: dict[str, Any], rooms: list[Segment]) -> list[str]:
    """Read room IDs from the ordered labels and discard duplicates."""
    valid_ids = {room.id for room in rooms}
    labels_to_ids = {_room_label(room): room.id for room in rooms}
    chosen: list[str] = []
    for item in user_input.get(CONF_START_ROOMS) or []:
        room_value = item.get("room_id") if isinstance(item, dict) else item
        room_id = labels_to_ids.get(room_value, room_value)
        if isinstance(room_id, str) and room_id in valid_ids and room_id not in chosen:
            chosen.append(room_id)
    return chosen


def _displayed_room_ids(
    rooms: list[Segment], chosen: list[str], scheme: str
) -> list[str]:
    """Return the room rows shown in the form, in their current order."""
    valid_ids = {room.id for room in rooms}
    selected = [room_id for room_id in chosen if room_id in valid_ids]
    return selected or _preset_room_ids(rooms, scheme)


def _rooms_schema(rooms: list[Segment], chosen: list[str], scheme: str) -> vol.Schema:
    """Show the scheme selector above a reorderable row for each room."""
    room_picker = SelectSelector(
        SelectSelectorConfig(
            options=[
                SelectOptionDict(value=_room_label(room), label=_room_label(room))
                for room in rooms
            ],
            mode=SelectSelectorMode.DROPDOWN,
        )
    )
    room_picker_config = room_picker.serialize()["selector"]
    ordered_rooms = ObjectSelector(
        ObjectSelectorConfig(
            fields={"room_id": {"selector": room_picker_config, "required": True}},
            label_field="room_id",
            multiple=True,
            translation_key="ordered_room",
        )
    )
    order_scheme = SelectSelector(
        SelectSelectorConfig(
            options=[
                START_ROOMS_ORDER_BASE_AT_END,
                START_ROOMS_ORDER_BASE_AT_START,
                START_ROOMS_ORDER_MANUAL,
            ],
            mode=SelectSelectorMode.DROPDOWN,
            translation_key="room_order",
        )
    )
    labels_by_id = {room.id: _room_label(room) for room in rooms}
    suggestion = [
        {"room_id": labels_by_id[room_id]}
        for room_id in _displayed_room_ids(rooms, chosen, scheme)
    ]
    return vol.Schema(
        {
            vol.Optional(
                CONF_START_ROOMS_ORDER,
                description={"suggested_value": scheme},
            ): order_scheme,
            vol.Optional(
                CONF_START_ROOMS,
                description={"suggested_value": suggestion},
            ): ordered_rooms,
        }
    )


def _chosen_rooms(
    user_input: dict[str, Any],
    rooms: list[Segment],
    current_scheme: str,
    displayed_order: list[str],
) -> dict[str, Any]:
    """Store room order and scheme without changing how the vacuum runs it."""
    scheme = user_input.get(CONF_START_ROOMS_ORDER, current_scheme)
    if not isinstance(scheme, str) or scheme not in {
        START_ROOMS_ORDER_BASE_AT_END,
        START_ROOMS_ORDER_BASE_AT_START,
        START_ROOMS_ORDER_MANUAL,
    }:
        scheme = current_scheme

    chosen = _room_ids_from_input(user_input, rooms)
    if not chosen:
        # An empty selection has always meant "all rooms" in this integration.
        if scheme == START_ROOMS_ORDER_MANUAL and CONF_START_ROOMS not in user_input:
            chosen = displayed_order
        else:
            default_scheme = (
                scheme if scheme != START_ROOMS_ORDER_MANUAL else START_ROOMS_ORDER_BASE_AT_END
            )
            chosen = _preset_room_ids(rooms, default_scheme)

    # Changing only the dropdown should apply that preset to the selected rooms.
    # If the row order itself changed, keep the user's order and mark it manual below.
    if scheme != current_scheme and scheme != START_ROOMS_ORDER_MANUAL:
        selected_ids = set(chosen)
        unchanged_order = [room_id for room_id in displayed_order if room_id in selected_ids]
        unchanged_order.extend(room_id for room_id in chosen if room_id not in displayed_order)
        if chosen == unchanged_order:
            chosen = [
                room_id
                for room_id in _preset_room_ids(rooms, scheme)
                if room_id in selected_ids
            ]

    if scheme != START_ROOMS_ORDER_MANUAL:
        selected_ids = set(chosen)
        expected_order = [
            room_id for room_id in _preset_room_ids(rooms, scheme) if room_id in selected_ids
        ]
        if chosen != expected_order:
            scheme = START_ROOMS_ORDER_MANUAL

    options: dict[str, Any] = {CONF_START_ROOMS_ORDER: scheme}
    default_order = _preset_room_ids(rooms, START_ROOMS_ORDER_BASE_AT_END)
    if chosen and chosen != default_order:
        options[CONF_START_ROOMS] = chosen
    return options


class MapGuardConfigFlow(ConfigFlow, domain=DOMAIN):
    """Pick the vacuum to wrap, then optionally the rooms `vacuum.start` cleans."""

    VERSION = 1

    def __init__(self) -> None:
        self._source: er.RegistryEntry | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return MapGuardOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            source = er.async_get(self.hass).async_get(user_input[CONF_ENTITY_ID])
            if problem := _find_problem(source):
                errors["base"] = problem
            else:
                await self.async_set_unique_id(source.id)
                self._abort_if_unique_id_configured()
                self._source = source
                return await self.async_step_rooms()

        schema = vol.Schema(
            {
                vol.Required(CONF_ENTITY_ID): EntitySelector(
                    EntitySelectorConfig(
                        filter=EntityFilterSelectorConfig(
                            domain=VACUUM_DOMAIN,
                            supported_features=["vacuum.VacuumEntityFeature.CLEAN_AREA"],
                        )
                    )
                )
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_rooms(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        source = self._source
        assert source is not None
        rooms = await _async_get_rooms(self.hass, source.entity_id)
        scheme = START_ROOMS_ORDER_BASE_AT_END
        displayed_order = _displayed_room_ids(rooms, [], scheme)
        if user_input is None and rooms:
            return self.async_show_form(
                step_id="rooms",
                data_schema=_rooms_schema(rooms, [], scheme),
            )

        state = self.hass.states.get(source.entity_id)
        return self.async_create_entry(
            title=state.name if state else source.entity_id,
            data={CONF_SOURCE_ID: source.id, CONF_ORIGINAL_ENTITY_ID: source.entity_id},
            options=(
                _chosen_rooms(
                    user_input,
                    rooms,
                    START_ROOMS_ORDER_BASE_AT_END,
                    displayed_order,
                )
                if user_input is not None and rooms
                else {}
            ),
        )


class MapGuardOptionsFlow(OptionsFlow):
    """Change the rooms and the order `vacuum.start` cleans."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        try:
            entity_id = get_source(self.hass, self.config_entry).entity_id
        except HomeAssistantError:
            return self.async_abort(reason="no_rooms")
        rooms = await _async_get_rooms(self.hass, entity_id)
        if not rooms:
            return self.async_abort(reason="no_rooms")
        current_scheme = _room_order_scheme(self.config_entry.options)
        chosen = self.config_entry.options.get(CONF_START_ROOMS, [])
        displayed_order = _displayed_room_ids(rooms, chosen, current_scheme)
        if user_input is not None:
            return self.async_create_entry(
                data=_chosen_rooms(user_input, rooms, current_scheme, displayed_order)
            )

        return self.async_show_form(
            step_id="init",
            data_schema=_rooms_schema(rooms, chosen, current_scheme),
        )
