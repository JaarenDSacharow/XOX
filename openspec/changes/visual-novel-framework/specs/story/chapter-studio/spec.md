# Spec Delta

## Purpose

Give the artist a way to write, connect, test and hand off complete XOX chapters without editing code or opening Unreal.

## ADDED Requirements

### Requirement: Hosted workspace
Chapter Studio SHALL be accessible at an HTTPS address from the first release. Only invited, enabled project members SHALL be able to read or change project data. The artist and director SHALL both be able to write and preview remotely without installing developer tools. The director SHALL control membership and release approval.

#### Scenario: Work remotely
- **WHEN** the invited artist opens the hosted link on a computer with only a supported browser and saves an incomplete chapter
- **THEN** the director can open that revision from another machine without exchanging files or running a service on either workstation.

#### Scenario: Denied access
- **WHEN** a signed-out, uninvited or revoked account requests chapters, backups, history, preview data or a release directly
- **THEN** access is denied even outside the editor UI. No unpublished chapter or private note is embedded in public assets.

### Requirement: Shared revisions
Each successful save SHALL create an identifiable revision with author and time. The service SHALL reject stale writes, retain unsaved edits for recovery and allow a prior revision to be restored as a new revision.

#### Scenario: Two people edit a scene
- **WHEN** the artist and director open the same version and the director saves first
- **THEN** the artist sees the conflict, can compare or save a separate copy and cannot silently overwrite the director's work.

#### Scenario: Connection interrupted
- **WHEN** the connection fails during a save
- **THEN** Studio shows that edits remain unsynced, keeps them available for retry or backup and indicates success only after the server acknowledges the revision.

### Requirement: Review and release
The artist SHALL be able to submit a specific revision for review and the director SHALL be able to return it with feedback or approve it. Only validated, approved revisions SHALL enter a game release. Later edits SHALL leave approved revisions unchanged.

#### Scenario: Approve exactly what was reviewed
- **WHEN** the artist saves a newer draft during review
- **THEN** the director can preview and approve the submitted revision by ID, and the newer draft remains unapproved.

### Requirement: Draft library
The artist SHALL be able to create, name, duplicate, reopen and save incomplete chapters in a browser. The library SHALL indicate unsaved changes and offer portable draft backup and restore.

#### Scenario: Interrupted session
- **WHEN** the writer saves a chapter with empty dialogue and an unconnected loss exit and reopens it
- **THEN** the draft retains both unfinished fields, scene order, links, notes and placeholder selections.

#### Scenario: Restore without overwriting
- **WHEN** an author imports a backup or playable chapter with an existing chapter ID
- **THEN** Studio opens a separate shared working copy, preserves the original and identifies the ID conflict before publishing both together.

### Requirement: Guided writing and branching
Studio SHALL offer an ordered scene list, editable dialogue rows, a linked branch map and plain-language controls for speakers, expressions, backgrounds, notes, choices, conditions, effects, fights and exits. Authors SHALL be able to create destinations inline, reorder lines, duplicate scenes and undo destructive edits without typing IDs or JSON.

#### Scenario: Build alternate scenes
- **WHEN** the writer adds a fight and creates scenes from the Win, Loss and Draw controls
- **THEN** each exit appears by name on the map, selecting an exit opens the destination, and the writer can link all three scenes to an existing chapter transition.

#### Scenario: Change a title or remove a scene
- **WHEN** the writer renames a scene, then tries to delete it
- **THEN** links survive the rename, the editor lists incoming links before deletion and undo restores the scene and its links.

### Requirement: Route rehearsal
Preview SHALL start at the chapter entrance or a selected scene with editable test flags, offer the player's choices, simulate all three fight results and show the route and changed facts. Preview SHALL leave the draft and player saves untouched.

#### Scenario: Compare consequences
- **WHEN** the writer steps back to a fight after previewing a win and selects Loss
- **THEN** preview restores the pre-fight state, follows the loss branch and displays only the effects earned on the new path.

### Requirement: Check and export
Studio SHALL distinguish incomplete drafts from playable exports, provide clickable diagnostics at the affected scene and field, and export validated content independently of the game directory.

#### Scenario: Fix an unfinished chapter
- **WHEN** the artist checks a draft with no loss link and a marked portrait placeholder
- **THEN** the missing link blocks playable export, the portrait produces a warning, draft backup remains available and repairing the link permits export if no other errors remain.
