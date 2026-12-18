---
name: "ha-set-cover-position"
description: "Set or move a Home Assistant cover (blind, shade, curtain) to a position via tools/ha.sh, and verify the motor settled."
---

# Set a Home Assistant cover position

Trigger: user asks to open, close, or move a blind, shade, or curtain (a `cover.*` entity) to a position.

## Steps

1. Issue the position service call: `tools/ha.sh /api/services/cover/set_cover_position '{"entity_id":"<cover.entity>","position":N}'` (0 = fully closed, 100 = fully open).
   Done when: the call returns without an error.
2. Wait ~15s for the motor to reach the position, then read the entity via `tools/ha.sh /api/states`.
   Done when: you have both the `state` and `current_position` for the entity.
3. Treat `state` `opening`/`closing` as in-progress even when `current_position` already equals the target — the state lags the position attribute briefly after reaching the target (observed: 50 requested, position=50 with state=closing, settled to open ~15s later). Re-check every ~15s until the state is `open` or `closed` AND `current_position` matches the request.
   Done when: both fields agree with the request.
4. Report success only after the settled state matches, and include the verified position in the reply.
   Done when: the reply states the verified position, not just the requested value.

## Known covers

- Office center blind: `cover.office_office_center_blind`
- Enumerate others by grepping `/api/states` for entity_id prefix `cover.`.

## Pitfalls

- A compound exec containing `sleep` returns as a background session; poll the process for the state readout instead of re-issuing the call.
