# striking

## ADDED Requirements

### Requirement: Committed strikes
The fighter SHALL have one-button lead/rear hands and legs with optional body and hook modifiers. Every move SHALL declare startup, active and recovery ticks, stamina cost, target, reach, legal follow-ups and contact socket. Accept one queued action up to six ticks early. Reject illegal, exhausted or interrupted actions without delayed attacks.

#### Scenario: Single press
- **WHEN** lead hand is tapped in neutral then held
- **THEN** one jab starts, costs stamina once and returns to guard. A press seven ticks before the next legal link expires.

#### Scenario: Whiff
- **WHEN** the defender leaves range after commitment
- **THEN** the strike completes recovery without snapping or damage.

### Requirement: Physical hit confirmation
Only active ticks SHALL sweep the attacking socket from previous to current pose against opponent hurt volumes. Choose earliest eligible contact, cap one per swing per opponent and resolve simultaneous contacts from the same pre-hit state.

#### Scenario: Overlapping volumes
- **WHEN** a fist crosses head and torso on two active ticks
- **THEN** only the earliest valid region receives one hit. Equal times use stable region order.

#### Scenario: Trade
- **WHEN** both active strikes connect on the same tick
- **THEN** both outcomes apply before stun or knockout cancels either action.

### Requirement: Combination voice
The third committed strike after two consecutive clean hits linked in the same combination SHALL request a single optional character bark such as “Ikuzo!” if tagged as a finisher. A call SHALL grant no hit, armor, extra damage, lockout or extension.

#### Scenario: Interrupted finisher
- **WHEN** a legal finisher starts then is countered before contact
- **THEN** one bark may start. Damage remains zero from the canceled move, and the chain clears.

#### Scenario: No automatic string
- **WHEN** two clean hits land without another button press
- **THEN** no third attack or bark occurs.
