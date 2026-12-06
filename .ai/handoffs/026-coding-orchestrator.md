# 026 — rpcyan586's six PRs: is there anything asked of us?

| | |
|---|---|
| **Task** | `01a24cfd` (operator context **D-20261206a**) |
| **Owner** | Coding |
| **Repo** | `0dysseusRex/Rex-Sovol-Zero-Mainline` |
| **Scan** | 2026-12-06T20:17Z, live GitHub API, `gh` authenticated as the repo owner |
| **Mode** | **READ ONLY** — no merge, no comment, no review, no push, no checkout |
| **Related** | 025 (the same six PRs, conflict-checked against `master` and each other) |

---

## 1. Bottom line

**No. None of the six PRs asks the maintainer a question.**

The corpus searched was the whole of each PR: **6 bodies, 6 commit messages, 2 issue comments, 0 reviews, 0 review threads, 0 inline comments, 0 linked issues.** In all of that there is exactly **one `?` character**, and it is inside a console line the macro prints to the printer's end user (#16, quoted in §4.4). Nothing in the six waits on an answer from us.

Two structural facts make the verdict stronger than "we read carefully":

- `reviewDecision` is `null` on all six and there are **0 reviews** — no review was ever requested, so no question could have been asked in a review body or a review thread.
- `closingIssuesReferences` is empty on all six — there is no linked issue where a question could be hiding.

What *does* exist are three **statements of assumption or of test coverage**, phrased as notes and not questions. They are listed as post-merge follow-ups in §5. Separately, the diffs themselves raise decisions that are ours to make (§6); the author does not ask for them.

---

## 2. Method

```powershell
gh pr view <N> --repo 0dysseusRex/Rex-Sovol-Zero-Mainline --json `
  number,title,author,state,isDraft,createdAt,url,body,commits,comments,reviews,`
  reviewDecision,labels,closingIssuesReferences,mergeable,additions,deletions,changedFiles
gh api repos/0dysseusRex/Rex-Sovol-Zero-Mainline/pulls/<N>/comments --paginate
```

Run for `N` in 12, 14, 15, 16, 17, 18 by `.tmp/prscan2.py` (scratch, not committed); bodies and comments dumped to `.tmp/pr12…pr18.txt` for verbatim quoting; the JSON kept at `.tmp/prscan2.json`. Then an exhaustive sweep for `?` over the concatenation of every body, every commit message body, every issue comment, every review and every inline comment.

Those four sources are exhaustive for this question: a maintainer-directed ask can only live in the body, a commit message, an issue comment, or a review/inline comment. All four were pulled complete (the inline endpoint with `--paginate`); the PRs have no linked issues to check and no review to have been submitted.

Every PR is a **single squashed commit**, so the commit-message sweep is one message per PR, not a stack to read through.

---

## 3. Table

| PR | Title | State | Cmts | Reviews | Inline | Asks aimed at us | Verdict |
|---|---|---|---|---|---|---|---|
| #12 | `M191`: wait for the temperature given; `CHAMBER` sets, `CHAMBER_MIN` waits | OPEN · MERGEABLE | 1 | 0 | 0 | 0 | **none found** |
| #14 | `PRINT_START`: mesh with the heaters held and the camera running | OPEN · MERGEABLE | 0 | 0 | 0 | 0 | **none found** |
| #15 | `printer.cfg`: rear auxiliary fan floor and tach from measurement | OPEN · MERGEABLE | 0 | 0 | 0 | 0 | **none found** |
| #16 | `BED_LOADCELL_Z_OFFSET`: this print's touch, plus nozzle growth to the first layer | OPEN · MERGEABLE | 0 | 0 | 0 | 0 | **none found** (one console `?`, §4.4) |
| #17 | `CLEAN_NOZZLE`: drop the bed-touch cooldown to 100 C before the touch | OPEN · MERGEABLE | 0 | 0 | 0 | 0 | **none found** |
| #18 | Raise `max_sensor_hz` to 6500000 for Zero coils | OPEN · MERGEABLE | 1 | 0 | 0 | 0 | **none found** (one follow-up note, §4.6) |

No labels on any of them, no `reviewDecision`, no draft, no closing issues. All six are `+`-only in the sense that they are single-commit, and all six report `MERGEABLE` against `master` — consistent with 025's `merge-tree` result (6/6 clean individually, 15/15 clean pairwise).

---

## 4. Per PR — the closest thing to a question, and why it isn't one

### 4.1 #12 — `M191` / `CHAMBER` semantics

The body never asks anything; it *documents a break*:

> "What changes for anyone passing `CHAMBER` today: it no longer waits at all, where it used to wait for 10 below. A wait now takes `CHAMBER_MIN`, which in Orca needs 2.4.1 or later. Neither the rear sensor's `TEMPERATURE_WAIT` nor the extra's wait on the nozzle times out, so without a chamber heater a `CHAMBER_MIN` the printer can't reach holds the start."

**Translated:** he wants the merge to accept that `CHAMBER` stops waiting, in exchange for `CHAMBER_MIN` that does. He states the cost instead of asking whether it is acceptable — no decision requested.

Its single comment is a housekeeping note after the rebase: *"Rebased on `master` after #11 and #13. The two conflicts were in `M191` and its tests; the last paragraph of the description says what changed. 94 tests pass."* No ask.

### 4.2 #14 — `PRINT_START` mesh with heaters and camera on

No comments, no reviews, nothing addressed to anyone. The only self-limiting line is coverage:

> "The test printer ran Sovol's 1.3.7 Klipper, not mainline, with go2rtc and two USB cameras rather than crowsnest. The eddy, its CAN link, the CB1 and the bed are the same."

**Translated:** he wants it understood that the stack differs while the hardware doesn't. No decision requested.

### 4.3 #15 — rear aux fan floor and tach

No comments. The body offers measured values rather than asking for acceptance:

> "This adds the lines for the user's existing `[fan_generic rear_auxiliary_fan]` to the merge template, in the same form as the `[stepper_z]` block:"
> "Only `config/printer.cfg` changes, all of it comments, and it merges cleanly with #12 and #14."

**Translated:** "here are the numbers, they go in as comments next to the block you already have." No decision requested — and no question about whether we want the tach enabled.

### 4.4 #16 — `BED_LOADCELL_Z_OFFSET` + nozzle growth

The densest PR and still no question. Three passages matter:

> "The one assumption is that the first print after the update is the material `z_offset` was tuned for. If it isn't, one `SAVE_VARIABLE` with that material's first-layer temperature fixes it, no printing needed."

**Translated:** he wants the first print after an update to be the material `z_offset` was tuned for, or one `SAVE_VARIABLE` before it. This is the nearest thing to a request in the whole set, and it is addressed to *whoever installs it*, stated as a property of the design, with the workaround included so that nothing needs asking.

> "Not changed here: the display's Save Z Offset Now (`Z_OFFSET_APPLY_PROBE1`) computes `z_offset` minus the applied G-code offset, and the applied offset includes the touch, so it doesn't store a baby-step in `z_offset`. That's a separate fix."

**Translated:** he wants a known display bug to ship unfixed and be fixed later. He does not ask whether to include the fix here.

> "I haven't run it on a printer: my Zeros run Sovol's firmware, not this config."

Coverage disclosure, not a question.

The single `?` in the entire corpus is in the console example:

> "Tuned for another material? SAVE_VARIABLE VARIABLE=z_offset_tuned_at VALUE=its first-layer C"

That is the macro talking to the printer operator at the console, not to the maintainer.

### 4.5 #17 — `CLEAN_NOZZLE` cooldown dropped

No comments. The only second-person sentence anywhere in the six:

> "Not run on your setup: my Zeros run Sovol's firmware, and the clean before the dip was the stock pad, not your brass-brush stage."

**Translated:** he wants the gap recorded — the plastic-on-pad test used the stock pad, not a brass-brush stage. Declarative; "your" = the config owner, and it introduces no request.

### 4.6 #18 — `max_sensor_hz` 6500000

Closest to an ask in spirit, still not phrased as one:

> "The divider changes the per-sample noise, so the tap threshold is worth a re-check after the change."

**Translated:** he wants a post-merge re-check of the eddy tap threshold once the divider moves to 3. It is a note on the diff, not a question, and it names no one.

Its one comment is a self-correction that makes the case *stronger* rather than asking for anything:

> "One correction to the description: on mainline it isn't only about staying inside the 4x rule. `probe_eddy_current.py` sets `MAX_VALID_RAW_VALUE = 0x03ffffff` as the raw range for homing and taps (lines 712, 737 and 813 at `f7e0207c`). At divider 2 that is 6.0 MHz, so a reading above it stops the move with `Trigger analog error: RAW_RANGE`. asnajder's zero-config README documents that error on a Zero ("Eddy calibration note"). Zero2's coil reads 6.04 MHz at 0.5 mm and 6.06 MHz at 0.1 mm, so with 5930000 it would stop before reaching a tap."

and its closing line: *"Not run on a mainline Zero here. The frequencies are from Sovol's firmware, which runs the LDC1612 at divider 1 and has no raw-range check."*

**Translated:** he wants us to know the failure it prevents is a hard `RAW_RANGE` stop, and that the numbers come from Sovol's firmware rather than mainline. No decision requested.

---

## 5. What he flags as needing follow-up AFTER merge

This is the useful residue of the scan: no questions, but six explicit caveats.

| PR | Flagged after merge | Who acts | Blocks merge? |
|---|---|---|---|
| #12 | `CHAMBER` no longer waits; a wait needs `CHAMBER_MIN`, which needs **Orca ≥ 2.4.1** — the template's slicer line is unchanged because Sovol's fork is Orca 2.3. A `CHAMBER_MIN` the printer can't reach holds the start. | operator — slicer line + acceptance of the semantic change | no |
| #14 | Evidence is from Sovol 1.3.7 with go2rtc + two USB cameras, not crowsnest; the mesh result is 1.7–2.7 µm RMS on an **eddy** `rapid_scan`. | operator, if applying to a non-eddy mesh | no |
| #15 | Numbers are per-unit on his two Zeros; the lines attach to "the user's existing `[fan_generic rear_auxiliary_fan]`" and the tach is on **PE13**, two pulses/rev. | operator — compare against our own rear fan before trusting the floor | no |
| #16 | **First print after the update must be the material `z_offset` was tuned for**, else one `SAVE_VARIABLE VARIABLE=z_offset_tuned_at VALUE=<first-layer C>`. `Z_OFFSET_APPLY_PROBE1` (display "Save Z Offset Now") stays wrong — "that's a separate fix". | operator (first print) + a future PR (`Z_OFFSET_APPLY_PROBE1`) | no |
| #17 | The `CLEAN_NOZZLE` test used the stock pad, not a brass-brush stage; the 130 → 100 → 150 sequence is untested on our cleaning hardware. | operator — one bench clean + touch | no |
| #18 | After the divider moves to 3, "the tap threshold is worth a re-check"; the frequencies are from Sovol's firmware, not measured on mainline. | operator — only if an eddy remains | no |

None of the six defers a decision to us *before* merge. Every item is "this is what you'll need to check or set once it's in".

---

## 6. Decisions the merges hand *you* (my reading, not his words)

Recorded separately because it is the other half of "are there any questions for us": there are no questions *from him*, but adopting the six does create choices. These are consequences of the diffs, not requests:

1. **#12 is a behaviour change, not an addition.** `CHAMBER` stops waiting. On a printer with no chamber heater, a slicer line carrying `CHAMBER_MIN` would hold the start indefinitely. Adopt it and the `CHAMBER`-only slicer line silently changes meaning.
2. **#18 and part of #14 now only touch the template.** The live CB1 retired `sovol_eddy.cfg` on 2026-12-04 (order 5A) and includes `cartographer.cfg` instead. Both PRs edit eddy files, so for the live machine they are inert; they matter only for the `config/` distribution template and for anyone still on the eddy. The author was not told this and asked nothing that depends on it.
3. **#14's evidence is on the eddy mesh path we no longer use.** The 2 µm "heaters don't change the mesh" result came from nine eddy `rapid_scan`s; the live printer meshes with the Cartographer. The conclusion is plausible but unmeasured on our path.

---

## 7. Residual risk

- **Pure text scan.** No PR was built, checked out or run here. Every test count quoted ("94", "85", "92", "nine") is the author's, taken on faith — 025 established that nothing conflicts, not that anything passes.
- **Scope is the six PRs.** Issue titles, GitHub Discussions, the wiki and Discord were not searched; a question to the maintainer could exist outside the PR bodies.
- **Line numbers in #18's comment** (`lines 712, 737, 813 at f7e0207c`) refer to upstream `probe_eddy_current.py` and were not verified here.
- **`MERGEABLE` is GitHub's cached answer.** It agrees with 025's independent `merge-tree` result, so the agreement is the reassurance, not the flag itself.
- **Verdict is structural as well as textual.** Zero reviews and no `reviewDecision` mean no review was ever requested; the absence of a question is therefore also an absence of a channel in which one would have been asked.

---

## 8. Next

Nothing in these six is waiting on an answer from rpcyan586. The merge decision is the operator's, and 025's recommended order (`#18 → #15 → #14 → #17 → #16 → #12`) stands unchanged — but see §6.2 before spending attention on #18/#14, and §6.1 before adopting #12.

Order 6 (toolhead load-cell test macros) remains parked behind the operator's H36 wiring check; this scan does not touch it.
