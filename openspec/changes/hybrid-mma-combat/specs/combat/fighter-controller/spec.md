# fighter controller

## ADDED Requirements

### Requirement: Playable training pair
Training Club SHALL offer one local player and a stationary, turning partner using the pilot fighter in a looping raised guard. Red starts at X +112 cm facing White at X −112 cm. Both start at Y 0 on the canvas. A fixed view SHALL show both starts. Reset SHALL restore positions, guard, facing and zero travel without duplicating fighters.

#### Scenario: Enter and reset
- **WHEN** Play begins or R or gamepad View is pressed after moving
- **THEN** exactly two fighters occupy the marks within 2 cm, facing each other within 2 degrees. Releasing movement keeps them there.

### Requirement: Footwork
The player SHALL advance or retreat with W/S or left stick Y, and circle left or right with A/D or left stick X. Use planar opponent direction and its perpendicular. Ignore stick magnitude below 0.18, preserve analog strength above threshold, normalize combined input to one and cap speed at 220 cm/s. Releasing controls SHALL stop travel within one update.

#### Scenario: Change range
- **WHEN** full advance is held for 0.5 seconds from reset at 60 Hz
- **THEN** separation decreases by 110 ± 5 cm. Retreat increases separation until blocked.

#### Scenario: Orbit
- **WHEN** a lateral input is held for one second at 60 Hz from reset
- **THEN** distance stays within 6 cm of 224 and both fighters face each other within 3 degrees. The partner stays on its mark.

#### Scenario: Opposed and diagonal input
- **WHEN** the player holds W and S or W and D
- **THEN** the first cancels and the second travels at no more than the full straight speed.

### Requirement: Safety
Fighters SHALL remain inside the ropes, keep at least 60 cm between centers, and stop safely if their opponent becomes invalid. Neither forward input nor a side change may push the partner. Reset takes priority over motion.

#### Scenario: Rope and contact
- **WHEN** holding retreat or advance for three seconds
- **THEN** the moving center stays at least 30 cm inside the ropes, the opponent remains fixed and retreat from contact works immediately.

#### Scenario: Lost target
- **WHEN** the partner disappears
- **THEN** the player stops and no invalid reference is read.
