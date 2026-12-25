---
name: Release QA
about: One per iOS submission. Runs docs/release-qa.md.
title: "Release QA vX.Y.Z"
labels: release-qa
---

**Build:** production #___ · **Kind:** first submission / update · **Areas changed:** ugc / auth / privacy / push / meta / ip

Plan: `docs/release-qa.md`. Updates run the ★ rows and the rows tagged with a changed area.
Add evidence as comments: a test name, a screenshot link, or an App Store Connect screenshot.

## Checklist (in order)

- [ ] 0 Live guidelines checked. Last updated: ____
- [ ] 1 Privacy consistency (rows 35, 59), if dependencies changed or first submission
- [ ] 2 CI green (T0)
- [ ] 3 Simulator pass on staging (T1), demo walkthrough done
- [ ] 4 Device pass on prod (T2), TestFlight internal
- [ ] 5 External Organizers dry run (first submission only)
- [ ] 6 `seed_demo.py --project=cardboard-party` run, demo sign-in confirmed on device
- [ ] 7 App Store Connect pass (T3): metadata push, screenshots, age rating, privacy label, export, contact, demo creds, notes
- [ ] 8 Submitted, set to manual release

## Rows

Gate rows (★):

- [ ] 3
- [ ] 8
- [ ] 9
- [ ] 10
- [ ] 11
- [ ] 13
- [ ] 15
- [ ] 17
- [ ] 22
- [ ] 24
- [ ] 25
- [ ] 29
- [ ] 31
- [ ] 34
- [ ] 40
- [ ] 46
- [ ] 49
- [ ] 54
- [ ] 58

Run in this release (list the row numbers):

Age-rating answers and reasons (row 43):

Re-shot screenshots (row 47):

Recording (row 16): re-recorded yes / no, iOS version ____, copy attached

Scryfall terms screenshot (row 15), dated ____:
