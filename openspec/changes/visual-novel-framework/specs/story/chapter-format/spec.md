# Spec Delta

## Purpose

Keep a chapter portable between the writing tool, the preview player and Unreal with the same route rules and stable references.

## ADDED Requirements

### Requirement: Stable story records
Playable content SHALL declare a format version, chapter ID, entry scene and stable IDs for scenes, lines, choices and encounters. A scene SHALL contain ordered presentation records and exactly one exit type, chosen from next scene, choice, fight, chapter transfer or explicit story end.

#### Scenario: Round trip
- **WHEN** a playable chapter is imported, retitled, reordered and exported
- **THEN** unchanged records retain their IDs, text, placeholder status, conditions, effects and destinations. Private author notes stay outside playable content.

### Requirement: Check playable routes
The checker SHALL reject duplicate IDs, broken references, undefined facts, empty unmarked lines, missing entry points, missing choice fallbacks, incomplete fight exits and cycles without any exit. It SHALL identify unreachable scenes and unresolved art or marked dialogue as warnings. Cross-chapter links SHALL resolve against the selected catalogue before publishing.

#### Scenario: Prevent a silent dead end
- **WHEN** a scene leads only to itself or every choice requires a fact
- **THEN** publishing is blocked until the scene has a way out or the choice includes an unconditional option, respectively.

#### Scenario: Follow a later chapter
- **WHEN** a chapter transfer names a missing chapter or scene
- **THEN** the checker identifies the source and missing destination and keeps the previous playable catalogue active.

### Requirement: Consistent publication
Studio and Unreal import SHALL apply the same validation rules. A playable export SHALL contain only supported declarative records and asset keys. Unknown versions, malformed content, executable expressions and duplicate catalogue entries SHALL fail safely.

#### Scenario: Protect a working build
- **WHEN** one invalid chapter accompanies a valid revision
- **THEN** the importer reports the offending chapter and field, publishes neither change and leaves the last working build playable.
