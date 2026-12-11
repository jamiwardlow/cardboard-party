Commit staged/unstaged changes, push to GitHub, and verify on staging.

1. Run `git status` and `git diff HEAD` to review what will be committed. If there is nothing to commit, say so and stop.
2. Draft a concise commit message focused on *why* the change was made (not just what). Show it to the user and ask them to confirm or adjust it before committing.
3. Stage the modified/untracked files that belong to the project (skip `.env`, secrets, binaries, `.coverage`). Prefer `git add <specific files>` over `git add -A`.
4. Commit with the confirmed message, ending with the Co-Authored-By line from the session's attribution instructions.
5. Push to GitHub: `git push origin main`.
6. If backend/web files changed, deploy to staging: `gcloud app deploy staging.yaml --project=cardboard-party-staging` and stream the output. If only `mobile/` changed, skip this and confirm the change was checked in the iOS Simulator.
7. Report success and remind the user to verify on staging (or in TestFlight, if they've shipped a build) before anything goes to prod.
