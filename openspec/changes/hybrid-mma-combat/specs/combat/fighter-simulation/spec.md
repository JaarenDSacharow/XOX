# fighter simulation

## ADDED Requirements

### Requirement: Fatigue and trauma
Each fighter SHALL start at 100 stamina and 100 integrity each for head, torso and each leg. Clamp to 0–100. Pay on commitment even on miss. Regenerate 12 stamina/s after 60 idle ticks outside guard and stun. Below 25 stamina, outgoing base damage is scaled by 0.8. Torso damage additionally removes equal stamina. A leg below 40 caps footwork at 75% until recovered.

#### Scenario: Fatigue
- **WHEN** a fighter at 20 stamina commits a 5-cost jab and misses
- **THEN** 15 remain through recovery and the first 60 idle ticks. The next 60 idle ticks restore 12.

#### Scenario: Local effect
- **WHEN** left leg integrity drops to 39
- **THEN** footwork cap becomes 165 cm/s, right leg remains unchanged and head FX remain unchanged.

### Requirement: Reaction and stoppage
Clean head damage of at least 18 in one hit SHALL interrupt for 24 ticks with a localized physical reaction and emit one major-hit event. Head or torso at zero SHALL end the bout by knockout or technical stoppage respectively. Simultaneous terminal hits SHALL produce a draw. Stop accepting commands and damage on terminal state.

#### Scenario: Major hit
- **WHEN** a clean 18-point head strike lands with 30 head integrity
- **THEN** 12 remain and one stun and one major event occur. A 17-point hit would not qualify.

#### Scenario: Terminal priority
- **WHEN** a final impact zeroes the head
- **THEN** emit one knockout, start the verified ragdoll and suppress overlapping portraits or repeated scoring.
