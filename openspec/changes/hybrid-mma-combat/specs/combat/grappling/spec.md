# grappling

## ADDED Requirements

### Requirement: Clinch entry
A standing grab SHALL require both fighters free, facing within 45 degrees, centers within 95 cm at contact, sufficient stamina and a collision-free paired pose. A denial during the 12-tick entry or failed alignment SHALL return both to individual control with 18 ticks of initiator recovery.

#### Scenario: Wall rejection
- **WHEN** the proposed entry would move either capsule outside the venue
- **THEN** cancel without teleport or orphaned lock.

#### Scenario: Accepted pairing
- **WHEN** a valid entry completes for 160 and 205 cm test fighters in either role
- **THEN** both hands remain within 3 cm of their assigned contacts in hold and both inputs remain available for grapple actions.

### Requirement: Ground and release
Clinch SHALL support break and takedown. A 15-tick defended takedown stays in clinch. An unopposed takedown enters ground guard with distinct top and bottom roles. Allow stand-up, sweep, short strike and submission attempts. Submission needs 120 accumulated control ticks. A correct defense removes two ticks per tick and escapes at zero. A legal uncontested break or stand-up finishes within 30 ticks.

#### Scenario: Escape
- **WHEN** bottom denies a submission with 40 progress for 20 ticks
- **THEN** return to ground guard without damage. At 120 uncontested ticks submission ends the match once.

#### Scenario: Cleanup
- **WHEN** reset, timeout or knockout occurs during any paired transition
- **THEN** release both locks, remove IK targets, and give the match framework control of both bodies.
