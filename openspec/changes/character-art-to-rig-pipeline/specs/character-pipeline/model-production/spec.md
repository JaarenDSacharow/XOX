# Spec Delta

## Purpose

Defines the geometry, topology, UV, texture, LOD and file-organization standards that every fighter character mesh must meet, so characters deform well in combat, look good in VN close-ups, and stay within performance budgets.

## ADDED Requirements

### Requirement: Real-world scale and orientation
Every character mesh SHALL be authored at real-world scale in centimeters, matching the height in its reference package to within ±1 cm. It SHALL face +X in UE5 terms after import, with its feet on the origin plane.

#### Scenario: Scale check on import
- **WHEN** a character listed at 183 cm is imported into the engine
- **THEN** its measured bounds height is between 182 and 184 cm, and its feet rest at Z = 0

### Requirement: Polygon budget for LOD0
The in-game LOD0 of a fighter (body, head, hair and default costume together) SHALL stay within 60,000 triangles. The head (including hair cards) MAY use up to 20,000 triangles of that budget to support VN close-ups.

#### Scenario: Within budget
- **WHEN** the validation check counts LOD0 triangles
- **THEN** the total is at most 60,000, or the character fails validation with the measured count reported

### Requirement: Level-of-detail chain
Each character SHALL provide at least four LODs: LOD0 (100%), LOD1 (about 50%), LOD2 (about 25%) and LOD3 (about 10%). All LODs MUST share the same skeleton and the same material slot order.

#### Scenario: LOD chain present
- **WHEN** the character is inspected in the engine
- **THEN** four or more LODs exist, each bound to the shared fighter skeleton

### Requirement: Deformation-ready topology
Body topology SHALL be quad-dominant, with edge loops that support extreme combat poses: at least three loops around each elbow and knee, radial loops at the shoulder and hip that allow a high kick (hip flexion at 120° or more) and overhead arm raise, and loops around the eyes and mouth for facial animation.

#### Scenario: High-kick deformation test
- **WHEN** the rig is posed in the standard high-kick test pose
- **THEN** the hip and groin area shows no collapsing, intersecting or candy-wrapper twisting when reviewed by the tech artist

### Requirement: UV and texel density standard
Each character SHALL use non-overlapping UVs in UV channel 0 with a body texel density of at least 10.24 px/cm at 4K. The face MAY use a higher density for close-ups.

#### Scenario: Overlapping UVs rejected
- **WHEN** the validation check detects overlapping UV islands in channel 0
- **THEN** the character fails validation with the affected material slot named

### Requirement: Cel-shaded texture set
Each material SHALL ship a cel-shading texture set: Base Color (sRGB, lit tone), Shade Color (sRGB, shadow tone) and a packed linear ILM mask (R=specular mask, G=shadow bias, B=specular size, A=inner line). Faces SHALL also ship a face shadow threshold map. Normal maps are optional.

#### Scenario: Texture set complete
- **WHEN** a material is imported
- **THEN** its Base Color, Shade Color and ILM textures exist with the correct color spaces, and the head material includes a face shadow threshold map

### Requirement: Outline support
Each character SHALL render a silhouette outline using an overlay or inverted-hull pass whose thickness is scaled by camera distance and painted per vertex. Screen-space post-process outlines SHALL NOT be required for a character to read correctly.

#### Scenario: Outline in close-up and gameplay
- **WHEN** the character is viewed in the VN close-up camera and the gameplay camera
- **THEN** the outline is visible and of consistent apparent thickness in both, with no post-process outline enabled

### Requirement: Runtime texture budget
Textures SHALL be authored at up to 4K but ship with a maximum in-game resolution of 2048 px for head and body and 1024 px for costume pieces, hair and eyes. A character's total resident texture memory SHALL NOT exceed 128 MB at the High preset or 48 MB at the Low preset.

#### Scenario: Texture memory check
- **WHEN** the validator sums the character's texture memory at the High and Low presets
- **THEN** both totals are within budget, or validation fails with the measured values

### Requirement: Hair as cards
In-game hair SHALL be built from alpha-tested hair cards on the skeletal mesh. Strand-based hair simulation SHALL NOT be used on fighters.

#### Scenario: Hair asset type
- **WHEN** a character's hair is inspected in the engine
- **THEN** it is card geometry on the skeletal mesh, with no groom asset attached

### Requirement: Material slot limit
A character SHALL use no more than 6 material slots at LOD0 (for example skin-body, skin-head, eyes, hair, costume-top, costume-bottom).

#### Scenario: Excess slots
- **WHEN** a character has more than 6 material slots at LOD0
- **THEN** validation fails and lists the slots

### Requirement: Modular costume pieces
Costume pieces that can change (fight shorts, gloves, story outfit) SHALL be separate skeletal meshes on the shared skeleton. Body areas that are always covered MUST be removable or hideable to prevent clipping. Every outfit flagged fight-capable SHALL pass the ROM test and carry its own hit and hurt volumes.

#### Scenario: Swap to story outfit
- **WHEN** a VN scene switches the character from fight gear to the story outfit
- **THEN** the outfit meshes swap without re-skinning, and no body geometry pokes through

### Requirement: Naming convention and source structure
All exported assets SHALL follow the naming pattern `<Prefix>_<CharacterID>_<Part>_<Variant>`, for example `SK_C001_Body_Default`, `T_C001_Body_BC` or `M_C001_Skin`. Source files SHALL be stored under the character's ID folder in the art source repository, alongside the reference package version they were built from.

#### Scenario: Fight in a story outfit
- **WHEN** the story calls for Rin to fight in her street outfit
- **THEN** the street outfit, flagged fight-capable, plays the ROM and combat test clips without the hoodie or cargo pants clipping through the body

#### Scenario: Asset name check
- **WHEN** an asset named `body_final_v3.fbx` is submitted
- **THEN** validation rejects it and reports the expected name format
