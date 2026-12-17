# match framework

## ADDED Requirements

### Requirement: Match lifecycle
The match SHALL progress through ready, live, break and result. Default to three 180-second rounds with 20-second breaks. Training allows indefinite time and reset. Only live ticks spend time and accept combat commands. Pause suspends the simulation and clears buffered input. At the final live tick resolve simultaneous contact before the bell.

#### Scenario: Bell
- **WHEN** a knockout connects on the last valid tick
- **THEN** knockout takes precedence over scoring. Later contacts do nothing and exactly one result is delivered.

#### Scenario: Decision
- **WHEN** a round expires without a finish
- **THEN** rank by effective damage, then clean hits, then control ticks. Award 10–9 or 10–10 on exact equality, sum after three rounds, and return a draw on equal totals.

#### Scenario: Break
- **WHEN** another round is due
- **THEN** restore starting positions and guard, clear temporary states, restore 40 stamina up to cap and retain regional trauma.

### Requirement: Accessible fight presentation
HUD SHALL show names, distinct side labels, time, round, stamina and damage warnings without color dependence. Training adds input history, active windows and range. Provide separate settings for portraits, voice, subtitles and reduced motion. At most one paired reaction per 15 live seconds and one callout per 10. Suppress overlays during transitions. Missing assets SHALL never stall combat.

#### Scenario: Simultaneous cues
- **WHEN** a combo call and a major reaction compete
- **THEN** terminal outcome takes priority, then confirmed reaction, then bark. Discard stale cues. Subtitles may remain enabled when voice is muted.

#### Scenario: Story handoff
- **WHEN** the match ends then the user continues
- **THEN** return the result once with bout ID, winner or draw, method, round, elapsed ticks and scores. A replay creates a fresh bout.
