# XOX Chapter Studio · hosted drafts

[Open Chapter Studio](https://xox-chapter-studio-8f27.web.app/) in Chrome or Edge. Sign in with the invited Google account. Open **Tutorial** for Molly's walkthrough or **How to write a chapter** below the live stage for a short example.

## Write and recover

Choose Library → New project, name the opening scene and type a line. Choose Fight under Exit and create a scene for each outcome, including a playable path after defeat. Use Branch map to inspect links and Check story to jump to issues.

+ Show if limits when a line or a choice appears. Its box searches every event in the project: facts (with where each is set), fight results (by scene, chapter or fight id) and player choices. Type a few words, such as `fight bell` or `ask coach`, and pick one. Next to it, choose Yes or No for a fact, or Win, Loss, Draw or Unset for a fight. Picking a choice means the player chose that option: Chapter Studio adds a fact, such as Picked “Ask coach” in Study footage, which that option remembers. Several Show if tests on one line must all be true. + New fact makes a fact of your own, which a choice or a fight route then sets with Remember. Older text drafts remain editable. Create scene-based copy preserves the original.

Save draft accepts unfinished branches. Saved means Firestore acknowledged the revision. Edits stay in the tab until saved. The shared draft body is limited to 100,000 characters including project structure. Use Backup to download a private JSON copy before leaving an unsynced session.

Chapter Studio keeps no copy on your computer by itself: until you save, your edits exist only in the open tab. Backup saves a file through your browser's normal download, so it lands in your Downloads folder (or wherever your browser saves downloads), named after the project title and today's date, for example `Film room 2026-12-20.draft.json`. Import opens a backup as a separate copy. Choose Save draft to share it. Keep backups out of the public build.

Choose a revision to see the older text alongside the current draft. Restore creates a new revision. A conflict means the shared head moved. Compare the latest text and use Save copy to keep both drafts, or back up your edits and open the latest version before merging. Retry the same save after an interrupted response to reuse the request ID.

## Rehearse and submit

1. Run **Check story**. Fix errors before rehearsal or submission. Warnings allow placeholders. Use **Backup** for incomplete drafts.
2. **Rehearse** starts at the selected scene. Choose **Story opening** for the whole project or any chapter entry in the selector. Test facts begin false. Change them in the side panel or choose a route. On the fight card, **Preview from here** applies that outcome. **Back** restores the previous state, including facts and fight results. Restart or close to discard the simulation.
3. Both roles can download **Export test** from rehearsal. This validated JSON contains only playable content and carries no approval.
4. **Save draft**, wait for **Saved**, then open **Review & release** and choose **Submit for review**. Each submission points to one immutable project revision, including all its chapters. Continue writing independently. Use **Refresh** to see decisions.
5. As director, choose **Preview revision** in the queue. Compare the revision ID with the submission. Return to the queue and either request changes with feedback or approve. A decision is final for that snapshot. A revision with changes needs its own submission.

## Freeze and reproduce an export

As director, check **Include in release** on approved snapshots, starting with the project whose opening should play first. **Freeze release** stores the ordered review IDs, director, server time and catalogue version. Each review ID binds a project and immutable revision. Each project must validate independently. Keep linked chapters in the same project. The combined catalogue shares asset and fact keys and rejects duplicate chapter or encounter IDs. The eight-project limit leaves room for membership checks within the Firestore rules read budget.

Choose **Download release** on the frozen entry. To reproduce it, reopen the queue and download the same catalogue version again. Studio fetches those exact approvals and revisions, validates the combined story again and compares the SHA-256 of the UTF-8 JSON with the frozen version before download. On Windows, compare the full version with `Get-FileHash -Algorithm SHA256 -LiteralPath .\your-download.json`. Test and release files both use xox-playable/v1. Use the frozen version to verify provenance. Private notes, feedback and layout remain outside the playable file. Import into Unreal is a separate step.

Molly's shared engine is maintained in school-info-app. The XOX script and adapter are local. Missing or stale narration falls back to text. The optional question bridge can be offline throughout writing, rehearsal and release.

For remote acceptance, use the hosted site in clean browser profiles on independent devices with both development workstations off. Have an invited artist create a disposable project, rehearse and submit it, then save a newer change. The director previews the earlier revision, requests changes, then approves a fresh submission. Freeze it and verify the download against its catalogue version. Record the date and outcome without personal data. Keep the artist invitation under director control.

## Director access

The staging project is `xox-chapter-studio-8f27` on Spark. It uses Google sign-in, one Standard Firestore database in nam5 and its own Hosting site. Only the director was provisioned. Membership is separate from Firebase console permissions.

To add the artist later, open [XOX Firestore](https://console.firebase.google.com/project/xox-chapter-studio-8f27/firestore/databases/-default-/data) as the project owner. In `members`, create a document using the artist's full lowercase Google email as its ID. Set `role` to the string `artist` and `enabled` to the boolean `true`. Send the site link separately. Revocation sets `enabled` to false. Connected clients clear the workspace on denial. Revocation cannot recall already downloaded text or clear a disconnected device until it reconnects.

Alternatively, use the following commands from Tools/ChapterStudio, replacing the example address. The helper uses the project owner's Firebase CLI login and does not send messages.

```powershell
npx -y --package firebase-tools@latest -c "node ops.mjs member xox-chapter-studio-8f27 artist@example.com artist"
npx -y --package firebase-tools@latest -c "node ops.mjs member xox-chapter-studio-8f27 artist@example.com off"
```

For the outstanding remote acceptance test, the invited artist saves a disposable draft from their own device. The director opens it on another machine, adds a revision and verifies the artist can compare versions. With the artist's work saved, disable the artist, check that the workspace clears and re-enable them. Record the date and outcome without publishing email addresses.

## Development and deployment

Use Node 22, npm, Chrome and JDK 25 for the emulator. Run from this folder. If Java 21 is the system default, set JAVA_HOME and prepend its Java 25 bin directory to PATH in the current shell only.

```powershell
npm ci
npm run build
npm test
npm run verify
npx -y firebase-tools@latest login:list
npx -y --package firebase-tools@latest -c "node ops.mjs deploy xox-chapter-studio-8f27"
node test/live.mjs
```

The project and Hosting site are pinned in target.mjs and firebase.json. Deploy only via the guarded command. Only the three generated files in dist are public. The site reads the Hosting web configuration and checks the web app ID at startup. Keep auth.local.json and CLI credentials out of version control. The separate ops.mjs auth command is for initial Google provider setup only.

For rollback use the [Hosting release history](https://console.firebase.google.com/project/xox-chapter-studio-8f27/hosting) to restore the previous working site. For a rules regression, test the previous compatible source in the emulator and deploy it from a clean checkout. Do not delete drafts or broaden access. If there is no prior safe release, disable access in members while repairing the site.

## Verification scope

The emulator suite uses only demo-xox-studio and simulated identities. It checks denial for signed-out, unverified, non-Google, nonmember and disabled accounts, cross-project access, membership edits, unauthorized release writes, forged authors, oversize payloads, orphan heads, stale batches and immutable history. It also exercises concurrent saves, acknowledgment replay and restore. Two isolated Chrome contexts test shared access, conflict display, copy and revocation. The hosted smoke test checks anonymous denial, public file boundaries, desktop and phone layouts and the Google redirect. It does not complete a personal sign-in.
