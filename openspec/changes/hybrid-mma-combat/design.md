# Design

## Context

The director wants MMA simulation with approachable controls and occasional expressive anime beats. Simulation decides contact. A voice can anticipate intent, while a dual reaction portrait tells the player what already happened. All numbers below are initial tuning proposals. The pilot uses two C001 instances until another fighter is ready.

## Goals / Non-Goals

Build offline 1v1 in UE 5.9 using the shared skeleton, sockets, combat channels and motion library. Keep the character pipeline separate. Phase 1 is a playable movement drill. No automatic strings, supernatural damage meter, online rollback, content purchases or dependency on final textures.

## Decisions

### 1. Movement drill

Use a dedicated copy of TrainingClub with its existing collision and ±112 cm start marks. A Blueprint reads local intent, turns the pair and moves only Red. Use the unit planar vector from Red to White and its right perpendicular. Project stick plus opposing digital inputs onto the unit disk. Scale by 220 cm/s and bounded delta. Keep centers within ±270 cm and at least 60 cm apart. Preserve lateral escape at contact. Guard is the default fighting stance. Use the existing idle loop as a placeholder while moving. A fixed camera covers the initial exchange. No change to startup maps.

### 2. Fight timeline and camera

From Phase 3, accumulate 60 Hz simulation ticks independently of render rate. Sample input edges once, retain held controls, expire queues, validate current states and pay costs, advance motion, sweep contacts, resolve defenses and apply both fighters' outcomes together. Then update fatigue, round state and presentation. Record tick, actor ID, input, state transition, move ID, contact region and outcome. Camera reads resolved poses only. Fit a bounding rectangle including limbs, ease midpoint and distance over 120 ms, handle wall obstruction before smoothing outward. Camera-relative input must never override opponent-relative motion.

### 3. Move data

Ticks count from button acceptance. Active begins after startup. Recovery follows the last active tick. Cost is paid once. Damage before modifiers is listed below. Reach in cm is a center-distance rejection bound. Inside reach, collision still decides. Use the existing hit_fist and hit_foot sockets with lead side from stance. Each move instance holds a set of victims. Disable scoring on passive overlap outside active frames.

| Input (pad / keyboard) | Move | Startup / active / recovery | Cost | Damage | Reach | Links |
|---|---|---|---|---|---|---|
| West / J | Jab | 8 / 3 / 12 | 5 | 6 | 112 | Cross, hook |
| North / I | Cross | 13 / 3 / 19 | 9 | 13 | 124 | Hook, rear kick |
| LB + West / Shift + J | Lead hook | 15 / 4 / 21 | 12 | 19 | 98 | None |
| South / K | Lead kick | 18 / 5 / 24 | 13 | 15 | 156 | Cross |
| East / L | Rear roundhouse | 23 / 5 / 31 | 19 | 23 | 174 | None |

Default target head, LT or Ctrl lowers hands to torso and kicks to near leg. Links open for the last six recovery ticks after clean contact only. Consume the oldest valid press once. Chain expires on neutral, miss, block or interruption. Hook and rear kick are tagged finishers. Example jab → cross → hook can draw a voiced challenge before the hook. Opponent may still slip or cover. Existing clips require authored contact windows. Missing clips fail closed.

### 4. Defense

RT or Space holds high guard, add body modifier for low. RB or Q plus a lateral direction initiates a 4 / 8 / 12 tick slip costing 6. A correct block costs half incoming base damage rounded up. Keep full precision until HUD display. A counter is a scoring tag only. Budget one transition per fighter per tick, with terminal, forced stun, paired action, defense, strike, then movement priority.

### 5. Condition and results

Resolve outgoing fatigue using pre-cost stamina. Apply zone loss after block reduction. Clamp all resources and tie bruising, cuts and redness to normalized head trauma via existing material parameters. Stun never stacks additively. Suppress all future hit windows of interrupted actions. Emit ordered immutable events keyed by bout, tick, actor, move and victim to prevent duplicate audio and scoring. Before Phase 5 use scripted full-stamina fixtures to test attacks and defense.

### 6. Grappling

Use a shared pair ID and a single joint transition per tick. Bind grab to RT + West or G. Cost 10 to enter, 15 to take down. Defender presses grab during entry to deny. In clinch use forward grab for takedown, back grab to break and low guard to stuff. Ground grab starts submission from top or sweep from bottom. Guard denies a sweep within 15 ticks and defends a submission. Back grab requests stand-up, West delivers a short strike (8 / 3 / 16, cost 5, damage 6). Successful sweep exchanges roles. Release both actors atomically before any reset. Reuse the paired RigGym IK checks and reject unsafe warps.

### 7. Practice and opponents

Record player intent after device mapping and before legality checks. AI sees only a delayed snapshot of range, posture, stamina band, opponent action and wall distance. Re-evaluate every six ticks, choose a seeded weighted legal action and feed the same queue. Prefer circling under pressure, guard on recognized threat and recovery at low stamina. Never issue hidden damage or speed multipliers.

### 8. Match and anime direction

Practice has independent reset and no automatic result handoff. Competitive mode freezes the score ledger once per round. Effective damage is actual integrity lost. Control counts only uncontested dominant ground or clinch ticks. Persist bout ID and ignore repeat callbacks. HUD uses side symbols, labels and bars. A major impact can trigger an original angled split of attacker and defender eyes, with a short ink flash and optional caption. Keep action readable. Use cached small portraits with expression variants, never two live cinematic renders. Missing portraits fall back to normal play. Effects consume live ticks for cooldowns. No hit stop, time dilation or blocking input. Use project art and character-specific licensed VO.

## Risks / Trade-offs

An idle loop can slide during the movement drill. Assess dedicated directional animation before final combat review. Close cameras risk hiding feet or crossing the cage. Run side swaps and wall tests on each venue. Benchmark two characters against the existing 3 ms combined GPU budget at Low 1080p, separately from total frame cost. Visual tests on development hardware cannot certify the minimum GPU.

## Migration Plan

Keep gameplay assets isolated from art validation. Launch the drill map explicitly and remove it from play rotation to roll back. Integrate later phases in numerical order with fixtures for unavailable consumers.

## Open Questions

Tune move timings, match length, bark frequency and final language choices through playtests. The defaults above allow implementation without waiting for an artist.
