# Spec Delta

## Purpose

Let players read illustrated scenes, make meaningful choices and resume the same route across chapters and play sessions.

## ADDED Requirements

### Requirement: Readable scenes
The player SHALL display a background, speaker name or narration, portrait and expression slots, dialogue, choices and an advance prompt. Explicit portrait and text placeholders SHALL remain readable and playable. Missing optional art SHALL fall back to a labeled silhouette or neutral background.

#### Scenario: Draft presentation
- **WHEN** a chapter requests a missing portrait and a marked dialogue placeholder
- **THEN** the reader sees the speaker, requested expression and a short placeholder line, can advance normally and never sees private writing notes.

#### Scenario: Deliberate advance
- **WHEN** a player holds confirm through a line, choice or return from combat
- **THEN** a single press advances at most one step and a fresh press is required to confirm a choice. Keyboard and gamepad can both navigate the reader.

### Requirement: Persistent choices
The runner SHALL present eligible choices in authored order, apply the selected effects once and remember named story facts and encounter results across joins and chapter changes. Conditions SHALL be evaluated against current saved facts.

#### Scenario: A promise survives a merge
- **WHEN** the player promises to return or declines and both paths later reach the same gym
- **THEN** the next chapter offers the promised conversation only to the player who agreed, while either player retains a valid route onward.

### Requirement: Story checkpoints
The runner SHALL save the current chapter, scene, line or pending interaction, decisions and facts on committed advances and transitions. Loading SHALL restore the checkpoint without replaying effects. Only an authored ending SHALL complete the story.

#### Scenario: Resume on a choice
- **WHEN** the player exits at a choice and reloads
- **THEN** the same available options appear with no answer assumed.

#### Scenario: Incompatible content
- **WHEN** a saved destination disappears or a save fails to write
- **THEN** the player receives a recovery message and can retain the last valid save without an automatic restart or silent route substitution.
