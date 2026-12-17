# defense

## ADDED Requirements

### Requirement: Directional defense
High guard SHALL cover head strikes and low guard body and leg strikes. Guard activates after two ticks and ends on release. A matching guard absorbs 90% of damage, consumes guard stamina and prevents clean-hit combo credit. A wrong guard leaves full damage. Guard cannot start during committed attacks, stun or grappling.

#### Scenario: Coverage
- **WHEN** an otherwise identical head strike lands on established high guard and low guard
- **THEN** only high guard reduces damage. A guard raised one tick before contact is late.

#### Scenario: Break
- **WHEN** a block spends the last guard stamina
- **THEN** that strike is reduced, guard releases and cannot restart for 30 ticks.

### Requirement: Evasion and counters
Slips and lateral steps SHALL move actual hurt volumes. A clean whiff SHALL leave the attacker vulnerable through recovery. A counter tag requires a clean strike during that recovery, without an automatic follow-up.

#### Scenario: Slip
- **WHEN** a straight clears the displaced head but a hook still sweeps it
- **THEN** only the hook hits. No universal invulnerability applies.

#### Scenario: Punish
- **WHEN** a defender lands a clean hand strike on the last recovery tick and repeats one tick later in a second test
- **THEN** only the first earns counter credit.
