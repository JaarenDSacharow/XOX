# Reference Package Template

Copy `_Template/` to `ArtSource/Characters/<C###_Name>/` for each new character.

```
00_Reference/
    v1/                     reference images for package version 1 (never edited after approval)
        <C###>_Turnaround_<Variant>_v1.png
        <C###>_Head_v1.png
        <C###>_Expressions_v1.png
        <C###>_Callouts_v1.png      (optional if callouts are in callouts.md)
    v2/ ...                 created only when the director changes the design
    character.md            vitals, fighting-style metadata, variants, callouts
    intake-checklist.md     filled checklist (one section per version)
    approval-record.md      director sign-offs + confirmed decisions
01_Blockout/ … 06_Export/   production stages (see design D7)
```

How to run intake: `docs/pipeline/intake.md`.
