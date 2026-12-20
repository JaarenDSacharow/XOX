# Proposal

## Why

XOX needs a fight that rewards real spacing, commitment, defense and fatigue management while remaining playable with simple inputs. The director wants anime interjections when an exchange earns them. Players should still be able to evade the final punch after hearing the shout.

## What Changes

Build a local one-on-one fight in eight increments, beginning with two instances of Rin in Training Club. Lock on automatically, teach one action at a time and expose timing and range in training. Add original voiced callouts and optional paired reaction portraits on confirmed heavy impacts. Use the same fight rules in every presentation mode.

## Capabilities

### New Capabilities

- `combat/fighter-controller` — Opponent-relative movement, stance, tracking and reset
- `combat/combat-camera` — Two-fighter framing, walls and reaction cuts
- `combat/striking` — Legal actions, commitment, contact and combination cues
- `combat/defense` — Guard, movement defense and punish windows
- `combat/fighter-simulation` — Stamina, localized trauma, physical reactions and stoppage
- `combat/grappling` — Contact, paired transitions, holds and escapes
- `combat/opponent-ai` — Training partners and fair bounded decisions
- `combat/match-framework` — Round flow, scoring, HUD and accessible presentation

### Modified Capabilities

None. The existing character pipeline supplies fighters, sockets, poses and test venues.

## Impact

UE 5.9 Blueprints, local controls, combat data, test maps and gameplay verification. Keep the existing skeleton and art workflow intact. First delivery covers controller play only. Networked play, final VO, story scripting, roster expansion and exact reproduction of a commercial HUD are outside this change.
