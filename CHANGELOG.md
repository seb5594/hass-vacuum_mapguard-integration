# Changelog

## 1.1.8

- Show each room's ID and name in the cleaning order list and call the flow Room cleaning order.

## 1.1.7

- Serialize the room selector nested inside the sortable list for compatibility with Home Assistant 2026.3.

## 1.1.6

- Keep the cleaning scheme optional in the flow schema so clients that submit the existing room list without a dropdown value retain the default scheme.

## 1.1.5

- Add a cleaning scheme selector and a draggable room list to the config flow. Manual room ordering is saved as its own scheme.

## 1.1.4

- Disabling the integration entry now gives the original vacuum its entity ID back, so dashboards and automations keep working. Enabling the entry swaps them again. Reloads and restarts keep the swap.

## 1.1.3

- Add the Cleaning category to the Marketplace manifest.

## 1.1.2

- Prepare a release validated by the shared HASS Marketplace workflow, including HACS and Hassfest without ignored checks.
- Keep the generated Marketplace submission files available as a workflow artifact.

## 1.1.1

- The room list shows the room names instead of their IDs and no longer has an edit button. Rooms can still be dragged into order and removed.

## 1.1.0

- The room order is a sortable list again. It shows the rooms the vacuum reports, in the order Start cleans them without a custom order (ascending by room ID), so you only drag, delete or add rooms.
- Without a custom order, Start cleans the rooms by ascending room ID.
- Added the Vacuum MapGuard icon and logo.

## 1.0.0

- First stable release. Requires Home Assistant 2026.3 or newer.
- `vacuum.start` cleans room by room instead of triggering the vendor's full clean, so the saved map is left alone.
- Optional room selection and order for `vacuum.start`, picked from the rooms the vacuum reports. Set in the setup flow and changeable under Configure.
- Home Assistant's own "Clean areas" dialog and `vacuum.clean_area` work on the proxy, in the order the areas were picked.
- Listed under Integrations, not as a helper.
