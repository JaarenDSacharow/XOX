# Spec Delta

## Purpose

Defines how a finished, rigged character enters the game engine. This covers import, physics and combat collision, retargeting, the rig-gym test level, and the validation gate that marks a character "engine-ready" for combat and visual-novel use.

## ADDED Requirements

### Requirement: Standard import profile
Characters SHALL be imported with the project's saved import profile: shared fighter skeleton, morph targets enabled, normals and tangents imported, the project unit scale, and no auto-generated skeleton. Imported assets SHALL land in `/Game/Characters/<CharacterID>/`.

#### Scenario: Import creates no duplicate skeleton
- **WHEN** a character is imported with the standard profile
- **THEN** it references the shared fighter skeleton, and no new skeleton asset is created

### Requirement: Physics asset for ragdoll and hit reactions
Each character SHALL have a Physics Asset with capsule bodies for the pelvis, spine, head, upper and lower limbs, hands and feet, with joint limits tuned for anatomical ranges. It must support blended physical hit reactions and full ragdoll on knockout.

#### Scenario: Knockout ragdoll
- **WHEN** a fighter is knocked out and switched to full ragdoll
- **THEN** the body falls with no limb passing through another, and no joint rotates past its anatomical limit

#### Scenario: Partial hit reaction
- **WHEN** a jab lands on the head while the fighter is animating
- **THEN** the head and neck show a physics-blended reaction while the rest of the body keeps animating

### Requirement: Combat hurtboxes and hitboxes
Each character SHALL expose hurt volumes (head, torso, liver/body, legs) and hit volumes attached to the combat sockets. They are sized to that character's mesh, so strike detection reflects each fighter's real proportions.

#### Scenario: Reach differs by fighter
- **WHEN** two fighters with different arm lengths throw the same jab from the same distance
- **THEN** the longer-armed fighter's fist hit volume reaches further, matching the visible mesh

### Requirement: Retarget profile to Mannequin
The project SHALL maintain one IK Rig and one IK Retargeter that map the UE5 Mannequin to the fighter skeleton, so mocap and marketplace animations can be brought in.

#### Scenario: Retarget marketplace clip
- **WHEN** a Mannequin locomotion clip is retargeted using the stored retargeter
- **THEN** it plays on the pilot character with no foot sliding beyond 2 cm, and hands stay within 3 cm of the source pose

### Requirement: Rig gym test level
The project SHALL contain a rig-gym level with an octagon-sized arena floor, turntable lighting, a VN close-up camera, a two-fighter grapple alignment station, and playback of the standard test animations: idle/guard stance, jab, cross, roundhouse kick, sidestep left/right, clinch entry and ROM.

#### Scenario: New character in rig gym
- **WHEN** a character is dropped into the rig gym and test playback is started
- **THEN** every standard test animation plays on it, and the close-up camera frames its face

#### Scenario: Grapple pairing check
- **WHEN** two characters are placed at the grapple station and the clinch entry plays
- **THEN** each attacker hand is within 3 cm of the defender's grab sockets after IK alignment

### Requirement: Engine-ready validation gate
A character SHALL be marked "Engine-Ready" only after an automated validation report passes (scale, triangle budget, LOD count, material slots, UV overlap, naming, skin influences, ARKit curve presence, sockets present) and the manual sign-offs are recorded (ROM test, close-up fidelity, director likeness).

#### Scenario: Automated check fails
- **WHEN** any automated validation check fails
- **THEN** the character stays "In Progress", and the report lists every failed check with measured values

#### Scenario: Full pass
- **WHEN** all automated checks pass and all three manual sign-offs are recorded
- **THEN** the character is marked "Engine-Ready", and the validation report is saved with the asset

### Requirement: Performance budget in arena context
Two engine-ready fighters together in the arena SHALL render within 3.0 ms GPU combined at 1080p, Low preset, on the minimum-spec target (GTX 1050 Ti / RX 570 class, 2 GB VRAM, 8 GB RAM), with the facial rig and secondary motion active.

#### Scenario: Two-fighter perf capture
- **WHEN** two engine-ready characters fight in the rig gym on a GTX 1050 Ti / RX 570 class machine
- **THEN** a GPU profile shows the characters' combined cost at or under 3.0 ms

### Requirement: Character GPU memory budget
Each engine-ready fighter SHALL use no more than 150 MB of GPU memory (meshes, morph targets and textures) at the Low preset, so two fighters, the arena and the UI fit within 2 GB of VRAM.

#### Scenario: Memory report
- **WHEN** two fighters are loaded in the rig gym at the Low preset and a GPU memory report is taken
- **THEN** each character's resident memory is at most 150 MB
