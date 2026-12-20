# Spec Delta

## Purpose

Carry a player from a story encounter through an MMA bout and into the correct authored aftermath, including a playable path after defeat.

## ADDED Requirements

### Requirement: Every result continues
Every encounter SHALL have explicit win, loss and draw destinations. Win and loss SHALL lead to distinct playable scenes. The loss scene SHALL include at least one readable beat and an onward route without a mandatory retry or immediate ending. Later story paths MAY rejoin. An author MAY explicitly send a draw to an existing aftermath.

#### Scenario: Loss opens a different story
- **WHEN** the player loses by KO, TKO, submission or decision and confirms Continue
- **THEN** the player enters the loss scene with the defeat recorded, can advance to new content and can save and resume there.

#### Scenario: Reject disguised game over
- **WHEN** a loss exit targets victory, an ending, a forced rematch or a scene with no way onward except retry
- **THEN** publication fails with a diagnostic on that encounter's loss exit.

### Requirement: Bind the correct bout
Story mode SHALL persist the expected bout ID, encounter, chapter and player side before combat accepts input. Only a matching confirmed result SHALL advance the story. The runner SHALL preserve method, winner, round, elapsed ticks and both scores for later use.

#### Scenario: Resolve from the player's perspective
- **WHEN** White wins and the player's assigned side is White
- **THEN** the win route is selected. With Red assigned to the player the same winning side selects loss.

#### Scenario: Draw and double stoppage
- **WHEN** the confirmed winner is DRAW from a tied decision or double stoppage
- **THEN** the authored draw route is selected without inferring victory from points or side.

### Requirement: Idempotent return and recovery
Applying a result SHALL commit the consumed bout ID, effects, recorded outcome and destination together. Duplicate, stale, missing or unrelated results SHALL never advance a different encounter. Standalone and practice sessions SHALL remain independent.

#### Scenario: Crash during return
- **WHEN** the result was saved but the story checkpoint write failed
- **THEN** retrying Continue or reopening the story applies that result exactly once, even after repeated callbacks.

#### Scenario: Abandoned fight
- **WHEN** the player leaves without a confirmed result or a standalone result exists
- **THEN** resume offers the pending encounter again without awarding a result. Restarting it creates a fresh ID and invalidates the abandoned attempt.
