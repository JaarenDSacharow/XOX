# Tasks

## 1. Fighter controller

- [x] 1.1 Build a playable Blueprint training pair in a separate Training Club drill map with raised guard, fixed camera, auto-facing, keyboard and pad footwork, safe separation and reset. Verify compilation, saved references and live movement.
- [x] 1.2 Exercise the controller in Unreal at both marks, on contact and at ropes, including drift, diagonal, reset and invalid target cases. Save reproducible tests and a control guide with observed results.

## 2. Combat camera

- [x] 2.1 Implement tracked standing and ground framing and obstruction recovery. Record safe-frame measurements across corner and crossover tests.
- [x] 2.2 Build paired reaction presentation and reduced-motion handling. Compare replay state with overlays enabled and disabled using synthetic hit events.

## 3. Striking

- [x] 3.1 Implement the move table, queue and timed sweeps. Verify jab, cross, hook, kick, range miss, one-hit overlap and trade fixtures.
- [x] 3.2 Route clean chains into optional finisher barks. Test an interrupted finisher and no-input expiry with a placeholder clip and subtitle.

## 4. Defense

- [x] 4.1 Implement guards and guard break. Verify head and body coverage at early and late boundaries against the move table.
- [x] 4.2 Implement slips and counter tags. Verify a straight miss, hook contact and last recovery tick punish.

## 5. Fighter simulation

- [x] 5.1 Connect stamina, four damage regions and motion scaling. Verify costs and threshold cases with a recorded exchange.
- [x] 5.2 Drive physical reactions, damage materials and terminal outcomes. Test 17 vs 18 damage, double KO, one major event and ragdoll limits.

## 6. Grappling

- [x] 6.1 Implement clinch entry, alignment and break. Verify both height orders, denial and wall cancellation.
- [x] 6.2 Add defended takedowns, guard, strikes, sweep, stand-up and submissions. Verify escape, terminal result and cleanup on interruption.

## 7. Opponent AI

- [x] 7.1 Build practice modes and command recording. Compare two reset loops and invalid command rejection.
- [x] 7.2 Implement seeded delayed decisions. Verify reaction floors at each difficulty, no future input access and legal escape under pressure.

## 8. Match framework

- [x] 8.1 Integrate ready, live, break, pause, reset, scoring and story return. Test timeout ties, final-tick KO, and single delivery per bout.
- [x] 8.2 Build HUD, training data and accessible cue settings. Verify 1080p readability, cooldowns, missing assets and replay parity.
- [ ] 8.3 Run complete standing, grappling and decision bouts. Record Low 1080p performance on minimum hardware, verify 60 fps target and document any miss before sign-off.
  *All bout paths passed. See docs/combat/matches.md for the RTX 4060 baseline. Minimum hardware capture outstanding.*
