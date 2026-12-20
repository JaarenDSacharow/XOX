# opponent ai

## ADDED Requirements

### Requirement: Practice modes
The partner SHALL support neutral tracking, fixed high or low guard, and recording and looping up to 600 ticks of player commands. Reset SHALL return to the selected mode and rewind playback. Invalid actions expire by player rules.

#### Scenario: Drill repeat
- **WHEN** a recorded jab, pause and sidestep play twice from identical reset poses
- **THEN** input ticks and resulting positions agree within one tick and 2 cm. Switching to neutral cancels pending playback.

### Requirement: Fair decision making
AI SHALL choose via the same command interface using delayed visible state, never buffered player intent or future random outcomes. Beginner, standard and advanced reaction floors are 24, 16 and 10 ticks. Use a reproducible seed, obey fatigue and reset all plans on round change.

#### Scenario: No input reading
- **WHEN** two identical states differ only in a queued player action
- **THEN** seeded decisions remain identical until the action is observable plus the reaction delay.

#### Scenario: Pressure
- **WHEN** an exhausted agent is pinned against a wall
- **THEN** it cannot cross the boundary or bypass cost. In 300 free ticks with a legal escape it attempts defense or repositioning.
