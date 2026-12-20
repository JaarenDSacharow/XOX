# XOX Chapter Studio · hosted drafts

[Open Chapter Studio](https://xox-chapter-studio-8f27.web.app/) in Chrome or Edge. Sign in with the invited Google account. Open **How to write a chapter** below the live stage for a guided example. Full story playback and game export are future work.

## Write and recover

Choose Library → New project, name the opening scene and type a line. Choose Fight under Exit and create a scene for each outcome, including a playable path after defeat. Use Branch map to inspect links and Check story to jump to issues.

+ Show if limits when a line or a choice appears. Its box searches every event in the project: facts (with where each is set), fight results (by scene, chapter or fight id) and player choices. Type a few words, such as `fight bell` or `ask coach`, and pick one. Next to it, choose Yes or No for a fact, or Win, Loss, Draw or Unset for a fight. Picking a choice means the player chose that option: Chapter Studio adds a fact, such as Picked “Ask coach” in Study footage, which that option remembers. Several Show if tests on one line must all be true. + New fact makes a fact of your own, which a choice or a fight route then sets with Remember. Older text drafts remain editable. Create scene-based copy preserves the original.

Save draft accepts unfinished branches. Saved means Firestore acknowledged the revision. Edits stay in the tab until saved. The shared draft body is limited to 100,000 characters including project structure. Use Backup to download a private JSON copy before leaving an unsynced session.

Chapter Studio keeps no copy on your computer by itself: until you save, your edits exist only in the open tab. Backup saves a file through your browser's normal download, so it lands in your Downloads folder (or wherever your browser saves downloads), named after the project title and today's date, for example `Film room 2026-12-20.draft.json`. Import opens a backup as a separate copy. Choose Save draft to share it. Keep backups out of the public build.

Choose a revision to see the older text alongside the current draft. Restore creates a new revision. A conflict means the shared head moved. Compare the latest text and use Save copy to keep both drafts, or back up your edits and open the latest version before merging. Retry the same save after an interrupted response to reuse the request ID.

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
