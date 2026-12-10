# Spec Delta

## Purpose

Defines the facial animation set every character head must support. One head asset then serves visual-novel dialogue, cinematic close-ups and in-fight pain and effort reactions, and can be driven by both hand-keyed animation and facial capture.

## ADDED Requirements

### Requirement: ARKit-compatible blendshape set
Every character head SHALL provide the 52 ARKit-named facial blendshapes (morph targets), for example `eyeBlinkLeft`, `jawOpen` and `mouthSmileLeft`, using the exact ARKit names.

#### Scenario: Facial capture drive
- **WHEN** an iPhone-captured Live Link Face performance is applied to the character
- **THEN** all 52 curves drive matching morph targets, with no missing-curve warnings

### Requirement: Custom VN expression shapes
Every character head SHALL provide at least the seven expressions from its reference package expression sheet (neutral, happy, angry, sad, surprised, determined, pain/effort). Each is available as a single named preset at full intensity.

#### Scenario: Expression matches reference
- **WHEN** the `Expr_Angry` preset is applied at full weight
- **THEN** the director judges it consistent with the angry expression on the character's expression sheet

### Requirement: Viseme support for dialogue lip-sync
The facial rig SHALL support a viseme set sufficient for lip-sync (at least the 15 Oculus/Meta viseme shapes, or an equivalent mapping built from the ARKit shapes) so VN dialogue can be lip-synced from audio.

#### Scenario: Lip-sync from audio
- **WHEN** a voiced dialogue line is played with automated lip-sync enabled
- **THEN** mouth shapes visibly follow the phonemes, with no unmapped viseme warnings

### Requirement: Eye and jaw bones
The skeleton head SHALL include `FACIAL_eye_l`, `FACIAL_eye_r` and `FACIAL_jaw` bones, so gaze direction (look-at targets during dialogue and fights) and jaw-drop reactions to impacts can be driven procedurally.

#### Scenario: Gaze at opponent
- **WHEN** a look-at target is set to the opponent's `cam_focus_head` socket
- **THEN** both eyes rotate toward it within anatomical limits

### Requirement: Close-up fidelity
The head SHALL hold up in a VN close-up shot (head filling 60% or more of a 1080p frame vertically), with no visible faceting on the silhouette and no texture blur on skin, eyes or lips.

#### Scenario: Close-up review
- **WHEN** the rig-gym close-up camera renders the head at 1080p
- **THEN** the director and the tech artist sign off on visual fidelity

### Requirement: Fight-damage facial states
When the reference package declares fight-damage states, the head SHALL support them through material parameters or decal layers (for example bruise intensity or a cut over the eye) that can be blended at runtime without swapping the mesh.

#### Scenario: Cel-shaded damage
- **WHEN** a character declares bruising, cuts and redness
- **THEN** each is a separate runtime parameter rendered in the cel style (flat-toned shapes, no realistic blood detail unless the director asks for it)

#### Scenario: Damage accumulates mid-bout
- **WHEN** the combat system raises the face damage parameter from 0 to 0.6
- **THEN** the declared bruising becomes visible proportionally, with no mesh swap or hitch
