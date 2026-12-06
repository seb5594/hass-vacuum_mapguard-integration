"""Constants for Vacuum MapGuard."""

DOMAIN = "vacuum_mapguard"

# The wrapped vacuum is tracked by its registry ID: its entity_id is exactly
# what this integration moves around, the registry ID never changes.
CONF_SOURCE_ID = "source_id"
# The entity_id the proxy takes over (for example "vacuum.robot").
CONF_ORIGINAL_ENTITY_ID = "original_entity_id"

# Option: IDs of the rooms `vacuum.start` cleans, in this order. Empty means all rooms.
CONF_START_ROOMS = "start_rooms"
# UI preference only; the vacuum still receives the room IDs from CONF_START_ROOMS.
CONF_START_ROOMS_ORDER = "start_rooms_order"

START_ROOMS_ORDER_BASE_AT_END = "base_at_end"
START_ROOMS_ORDER_BASE_AT_START = "base_at_start"
START_ROOMS_ORDER_MANUAL = "manual"
