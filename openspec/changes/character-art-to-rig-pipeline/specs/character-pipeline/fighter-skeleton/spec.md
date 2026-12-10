# Spec Delta

## Purpose

Defines the single shared skeleton every fighter uses, its fighting-specific sockets and IK targets, and the skinning quality bar. Any combat or VN animation can then play on any character, and paired grappling animations line up between two fighters.

## ADDED Requirements

### Requirement: Single shared skeleton hierarchy
All fighter characters SHALL be skinned to one shared skeleton. Its core bone names and hierarchy match the UE5 Mannequin (Manny/Quinn) layout: root, pelvis, spine_01–spine_05, neck_01–neck_02, head, clavicles, arms, hands with full fingers, thighs, calves, feet and balls.

#### Scenario: Animation sharing
- **WHEN** a jab animation authored on character A is played on character B
- **THEN** it plays without retargeting, because both characters reference the same skeleton asset

#### Scenario: Mannequin-compatible content
- **WHEN** a third-party animation authored for the UE5 Mannequin is imported
- **THEN** it can be retargeted to the fighter skeleton with a stored retarget profile, with no per-bone manual fixes

### Requirement: Bind pose standard
The skeleton and every character mesh SHALL be bound in an A-pose with arms 45–55° below horizontal (the Mannequin/Quinn bind is ~53°), palms facing down, fingers slightly spread, and feet shoulder-width apart pointing forward.

#### Scenario: Bind pose mismatch
- **WHEN** a mesh is delivered bound in a T-pose
- **THEN** validation fails, and the mesh MUST be rebound to the standard A-pose

### Requirement: Root motion bone
The skeleton's `root` bone SHALL sit at the ground plane under the pelvis and SHALL carry all horizontal translation and yaw for locomotion, sidesteps, lunging strikes and takedowns.

#### Scenario: Sidestep root motion
- **WHEN** a sidestep animation is played with root motion enabled
- **THEN** the character's capsule moves laterally by the distance the animation authored

### Requirement: Twist and corrective bones
The skeleton SHALL include twist bones for upper arm, lower arm, thigh and calf (at least one each, per side), so that punches, kicks and grappling rotations do not produce candy-wrapper deformation.

#### Scenario: Forearm rotation
- **WHEN** the hand rotates 90° for a corkscrew punch
- **THEN** the forearm twist is spread across twist bones with no visible wrist collapse

### Requirement: Combat sockets
The skeleton SHALL define named sockets used by gameplay: `hit_fist_l/r`, `hit_foot_l/r`, `hit_knee_l/r`, `hit_elbow_l/r`, `hit_head`, `grab_collar`, `grab_waist`, `grab_wrist_l/r`, `grab_neck`, `fx_face`, and `cam_focus_head`.

#### Scenario: Strike contact lookup
- **WHEN** the combat system queries `hit_fist_r` during a cross
- **THEN** the socket exists on every fighter at the knuckle contact point

#### Scenario: Grapple alignment
- **WHEN** two fighters enter a clinch
- **THEN** the attacker's hand IK target can be aligned to the defender's `grab_neck` or `grab_collar` socket

### Requirement: IK target bones
The skeleton SHALL include virtual IK bones that follow the Mannequin convention (`ik_foot_root`, `ik_foot_l/r`, `ik_hand_root`, `ik_hand_gun`, `ik_hand_l/r`) so the engine can plant feet on the canvas and align hands during grapples.

#### Scenario: Foot planting during sidestep
- **WHEN** the character sidesteps on the arena floor
- **THEN** foot IK keeps the planted foot from sliding by more than 1 cm

### Requirement: Skinning quality bar
Skin weights SHALL have at most 8 influences per vertex (UE default), be normalized, and pass the standard Range-of-Motion (ROM) test animation without interpenetration at the shoulders, elbows, hips, knees or neck.

#### Scenario: ROM test pass
- **WHEN** the standard ROM animation (arm raises, deep squat, high kick, torso twist, neck rotations, guard stance) plays on the character
- **THEN** the tech artist records a pass, with no visible collapse or mesh tearing

#### Scenario: Influence overflow
- **WHEN** any vertex has more than 8 bone influences
- **THEN** validation fails and lists the vertex count over the limit

### Requirement: Proportion variance within retarget tolerance
Characters MAY vary in height and build. Bone lengths SHALL differ from the shared skeleton's reference proportions only through bone translation, and stay within a range that the stored retarget and IK setup can handle (height from 150 cm to 215 cm).

#### Scenario: Heavyweight vs flyweight
- **WHEN** the same kick animation plays on a 160 cm and a 205 cm fighter
- **THEN** both play without foot sliding beyond 2 cm or the kicking leg hyperextending, after IK correction
