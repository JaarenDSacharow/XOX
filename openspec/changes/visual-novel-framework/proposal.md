# Proposal

## Why

XOX already records who won a fight, but the player has nowhere to go after the result. The artist who writes the chapters needs to draft, connect and play through alternate scenes while character textures and final dialogue are on hold.

## What Changes

- Give the remote artist and director a hosted, invite-only Chapter Studio modeled on Fog Over the Commons Case Studio. Add shared cloud drafts, version history, conflict protection, a chapter library, guided scene editing, branch map, draft backups, validation, preview and playable export.
- Let a choice change later dialogue or unlock a route, including after paths rejoin or a chapter ends.
- Require a fight loss to continue into its own playable scene. Provide win, loss and draw exits and preview each outcome without launching a fight.
- Play chapters in Unreal with labeled portrait and dialogue placeholders. Preserve story progress across saves, combat and chapter transitions.
- Deliver a small noncanonical example with two chapters to exercise the entire workflow.

## Capabilities

### New Capabilities

- `story/chapter-studio` — Authenticated collaboration, writing, connecting, checking, previewing and sharing chapters.
- `story/chapter-format` — Versioned story data, references, validation and import.
- `story/visual-novel` — Scene presentation, choices, persistent consequences and resume.
- `story/combat-routing` — Story fight identity, outcome routing and recovery.

### Modified Capabilities

## Impact

The editor source lives under Tools. The first release needs its own hosted site, authentication, shared storage and server-enforced permissions. Reuse the Fog workflow in a separate XOX project. Chapter sources and generated Unreal story assets stay separate. The story runner consumes the existing BP_BoutResult contract and introduces a story-specific launch and return path. Standalone FootworkDrill, practice, existing saves and match rules retain their behavior. Final artwork, finished scripts and texture work remain out of scope.
