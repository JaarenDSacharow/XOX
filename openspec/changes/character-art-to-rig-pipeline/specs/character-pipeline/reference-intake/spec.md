# Spec Delta

## Purpose

Defines what reference material the director gives the 3D team for each character, and the review gate that makes sure modeling starts from complete, unambiguous designs.

## ADDED Requirements

### Requirement: Character reference package contents
Each character entering 3D production SHALL have a reference package. It MUST contain an orthographic full-body turnaround (front, side and back at minimum) in a neutral A-pose or T-pose at one consistent scale, a height in centimeters, a face close-up (front and 3/4), and color and material callouts for skin, hair, eyes and each costume piece.

#### Scenario: Complete package accepted
- **WHEN** a package contains front, side and back orthographic views in A-pose or T-pose, a stated height, face close-ups, and color/material callouts
- **THEN** the package is marked "Intake Complete" and the character can enter modeling

#### Scenario: Missing view blocks modeling
- **WHEN** a package is missing any required orthographic view or the height callout
- **THEN** the package is marked "Intake Incomplete" with the missing items listed, and modeling SHALL NOT begin

### Requirement: Reference resolution
Each full-body view in a reference package SHALL be at least 2000 px tall, and face close-ups at least 1500 px tall. A package below this MAY be used for blockout only; sculpting SHALL NOT begin until the higher-resolution sources are supplied.

#### Scenario: Low-resolution sheet
- **WHEN** a turnaround's full-body views are 440 px tall
- **THEN** the package is flagged "Blockout Only", and a higher-resolution source is requested before sculpting

### Requirement: Loose images are converted to sheets before modeling
When the director provides loose images (illustrations, poses, mood art) and no character sheet, the team SHALL first produce a draft character sheet from them that meets the package requirement. The director MUST approve that sheet before modeling begins.

#### Scenario: Illustration-only submission
- **WHEN** the director provides only posed illustrations of a character
- **THEN** a concept or 3D artist produces a draft orthographic A-pose sheet from them and submits it for director approval

#### Scenario: Director approves derived sheet
- **WHEN** the director approves the derived sheet
- **THEN** that sheet becomes the source of truth for modeling, and the original illustrations are kept as supplementary reference

### Requirement: Expression reference for visual novel use
The reference package SHALL include an expression sheet showing at least neutral, happy, angry, sad, surprised, determined and pain/effort, drawn on the character's own face.

#### Scenario: Expression sheet present
- **WHEN** the package includes the seven required expressions
- **THEN** the facial rig team can use it as the acceptance reference for the character's custom expressions

#### Scenario: Expression sheet absent
- **WHEN** no expression sheet is provided
- **THEN** body modeling may proceed, but the facial rig SHALL NOT be accepted until the expression reference is supplied or the director explicitly waives it

### Requirement: Fighting-style metadata
The reference package SHALL record the character's fighting style or discipline, stance (orthodox or southpaw), and body type notes (for example a heavyweight build or a lean striker). These guide proportions and the default animation set.

#### Scenario: Metadata recorded
- **WHEN** a package is submitted
- **THEN** it includes fighting style, stance and build notes, or it is marked "Intake Incomplete"

### Requirement: Costume variants and fight-damage states declared up front
The reference package SHALL list every costume variant and visible fight-damage state (such as bruising, swelling or torn clothing) the character needs, or explicitly state that there are none.

#### Scenario: Variants declared
- **WHEN** a character needs a story outfit and a fight outfit
- **THEN** both are listed in the package with their own callouts before modeling begins

### Requirement: Director sign-off on intake
Each reference package SHALL carry a recorded director approval (name, date and package version) before it moves to modeling. Any later change to the approved design MUST create a new package version.

#### Scenario: Design changes after approval
- **WHEN** the director changes an approved character design
- **THEN** the package version is incremented, and the change is listed as a delta against the previous version
