# combat camera

## ADDED Requirements

### Requirement: Fight framing
The camera SHALL frame both fighters about their midpoint with 10% horizontal and 5% vertical safe margins at 16:9 across 0.6–6 m separation. Preserve screen sides until a real crossover. Sweep against scenery, retract or fade occluding foreground elements and restore within 0.3 s after clearance.

#### Scenario: Corner pressure
- **WHEN** fighters circle into a corner at standing and ground heights
- **THEN** both heads and active contact stay visible. A blocked shot recovers without a 180 degree cut.

#### Scenario: Crossover
- **WHEN** fighters pass and the separation axis briefly collapses
- **THEN** retain the last valid axis until separation exceeds 60 cm, then ease toward the new axis without reversing input.

### Requirement: Impact presentation
On a confirmed major hit the camera MAY show an original split portrait of both fighters for at most 300 ms. The overlay SHALL preserve the center action, clock and defense information, never move world time, and cancel on another damaging contact or transition. Reduced motion SHALL remove shake and cuts.

#### Scenario: Unconfirmed strike
- **WHEN** a heavy misses, trades, or is fully blocked
- **THEN** no portrait is queued.

#### Scenario: Parity
- **WHEN** the same inputs play with full, reduced and disabled effects
- **THEN** positions, accepted commands, damage, result and simulation ticks match.
