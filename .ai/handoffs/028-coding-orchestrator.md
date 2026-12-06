# 028 — Post-merge follow-ups: test fix pushed, #12 closed out, merge-commit style recorded

| | |
|---|---|
| **Task** | `01a24d3b` (operator **D-20261206c**, answers to 027 §8) |
| **Owner** | Coding |
| **Repo** | `0dysseusRex/Rex-Sovol-Zero-Mainline` (`origin`) |
| **Result** | `origin/master` `2677732` → **`3f81f53`**; second and final comment on #12; suite **107/107 OK** on the pushed tip |
| **Authorised scope** | push the parked test fix · one closing comment on #12 · record the merge-commit preference. Nothing else. |
| **Not done by design** | no force, no revert, no PR state/label/branch change, no live CB1 change, no `Live Printer/` change |

---

## 1. Bottom line

Three decisions, three actions, all done:

1. **The parked test fix is on `master`** as `3f81f53`, a normal non-force commit on top of `2677732`. Suite re-run on the pushed tip: **107 tests, 0 errors, 0 failures**. Verified with `git ls-remote`.
2. **#12 has its closing comment** — https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/pull/12#issuecomment-7465176645 — naming both `2677732` (README) and `3f81f53` (test harness).
3. **Merge-commit preference recorded** in §3 for the Orchestrator to mirror into `DECISIONS.md`. Nothing in the six landed commits was rewritten, and nothing will be.

One correction to the assignment text, noted here rather than silently adopted: the patch does **not** touch `_render_with_macro_params` or `_load_kcup_template`. Neither function exists in the tree. The real call sites are `print_start()` in `tests/test_print_start.py:20` and an **inline render** at `tests/test_nozzle_growth.py:146`. I applied the patch that was actually parked and proven in 027 §8 — same two files, same two edges.

---

## 2. The push

**Commit `3f81f53089e41141b68383e0a81e6ecbfa44469b`** — *"tests: give PRINT_START renders a printer stub after the #12 change"* — 2 files, **+6 / −3**.

| File | Change |
|---|---|
| `tests/test_print_start.py` | `print_start()` gains `printer = {"print_stats": {"state": "printing"}}` and passes it to `.render(...)` (+ docstring corrected, below) |
| `tests/test_nozzle_growth.py` | the inline `PRINT_START` render at :146 passes `printer={"print_stats": {"state": "printing"}}` |

The message explains the merge-sequence side effect, which is the reason the fix exists: *#12 made `PRINT_START` branch on `printer.print_stats.state`; the two render sites were written by #14 and #16 against the pre-#12 macro and read `params` only; each PR was green alone, only the merged sequence is red.* It also records why neither author could have caught it — #12's 94-test run predates those two files, and #14/#16 ran before the `print_stats` branch existed.

**Docstring: included** (the assignment left it to my call). One line, at `tests/test_print_start.py:20`:

```diff
-    """PRINT_START reads only its params, so rendering it shows what it sends."""
+    """PRINT_START reads its params and the print state, so rendering it shows what it sends."""
```

Reason to include it: it is the sentence that caused the bug. A helper that documents a false precondition about the macro is how the next render helper gets written wrong too, so leaving it would have pushed the trap one PR downstream. It is one line, in the same file, in the same commit.

**Procedure:**

```
git worktree add --detach .tmp/wt-fix origin/master      # 2677732
git -C .tmp/wt-fix apply --check .tmp/tests-fix.patch   # clean
git -C .tmp/wt-fix apply .tmp/tests-fix.patch
<docstring edit>
py -3 -m unittest discover -s tests                     # 107 tests, OK
git -C .tmp/wt-fix commit -F .tmp/c028-tests.txt
# FF check: HEAD~1 == origin/master (2677732)  -> safe
git -C .tmp/wt-fix push origin HEAD:master              # 2677732..3f81f53, no --force
git ls-remote origin refs/heads/master                  # 3f81f53…
git worktree remove --force
```

The push output was a fast-forward on `master` (`2677732..3f81f53`), not a force, and not to any other ref. No PR was created for it — the assignment asked for a direct commit, so the merge-commit shape does not apply here.

**Verification on the pushed tip**, in a second throwaway worktree at `origin/master`:

```
HEAD is now at 3f81f53 tests: give PRINT_START renders a printer stub after the #12 change
Ran 107 tests in 1.555s
OK
```

`git worktree list` afterwards shows only the main checkout. Both scratch worktrees were removed.

**`.tmp/tests-fix.patch`: kept.** It is untracked, `.tmp/` is gitignored, and it is now superseded by `3f81f53`. Kept because it is the evidence of what was reviewed and proven in 027 §8 — deleting it would leave the handoff citing a file that no longer exists. It never enters a commit.

---

## 3. Governance — merge style for future rpcyan586 PRs

For the Orchestrator to mirror into `.ai/DECISIONS.md` as the operator's answer 2:

> **Decision (D-20261206c):** future rpcyan586 PRs on `Rex-Sovol-Zero-Mainline` land via **`gh pr merge --merge`** (real merge commits, preserving the branch and its commits), matching `#11`, `#13` and the `#6`–`#8` lineage.
>
> **The six already-merged PRs are not to be rewritten.** `#18` `20fdb84`, `#15` `a9779d9`, `#14` `9d14fe0`, `#17` `81a15cd`, `#16` `00d9eaa` and `#12` `8d550d3` stay as squash commits. Squash has precedent in the repo (`#9`), so the history is mixed but not wrong, and rewriting it would need a force-push that the standing rules forbid.

Operational note for whoever runs the next merge: `gh pr merge <N> --merge` on a PR whose branch is behind can still produce a clean merge commit (GitHub is not fast-forwarded by default), so no rebase is needed; check `mergeable` first, exactly as was done for the six.

---

## 4. The #12 closing comment

**URL:** https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/pull/12#issuecomment-7465176645
**Posted:** 2026-12-06T21:21:58Z · **one** comment · PR still `state=MERGED`, `mergeCommit=8d550d3`, `labels=0`

**Verbatim:**

> Closing the loop on both follow-ups:
>
> - The README upgrade note landed as `2677732` — `CHAMBER` is now documented as set-only, with `CHAMBER_MIN` (and its OrcaSlicer ≥ 2.4.1 requirement) as the way to wait, right next to the start-G-code block.
> - The merged-tree test-harness fix is pushed as `3f81f53`. Your `printer.print_stats.state` branch in `PRINT_START` left the `#14`/`#16` render helpers without a `printer` context, so the suite only went red once all six PRs landed together — it is 107/107 now. Nothing wrong with your change; the helpers simply predate it.
>
> Still nothing needed from you, and no further changes are planned on our side.

PR #12 now carries **3 comments total**: the author's rebase note, our merge reply (`7464506349`), and this one. Both of ours were written to close a loop rather than to request anything, and this one explicitly says no further changes are planned, so the thread should not need another visit.

The comment deliberately credits the macro's author rather than blaming the helpers: the helpers were correct when written, and the only thing that changed is that `PRINT_START` grew a new precondition.

---

## 5. Verification summary

| Check | Command | Result |
|---|---|---|
| Patch applied cleanly to `2677732` | `git apply --check` | exit 0 |
| Suite before push | `py -3 -m unittest discover -s tests` | 107 tests, `OK` |
| Commit parent is the previous tip | `git rev-parse HEAD~1` vs `origin/master` | both `2677732` → FF-safe |
| Push was fast-forward, non-force | `git push origin HEAD:master` output | `2677732..3f81f53` |
| Remote tip | `git ls-remote origin refs/heads/master` | `3f81f53089e4…` |
| Suite on the pushed tip | fresh worktree at `origin/master` | `Ran 107 tests in 1.555s` / `OK` |
| #12 unchanged apart from our comment | `gh pr view 12 --json state,labels,comments` | `MERGED`, `labels=0`, 3 comments |
| Local bench untouched and not pushed | `git rev-list --count` | `master` `3fa00b7`, 61 ahead / 19 behind; nothing pushed |
| Worktrees cleaned | `git worktree list` | only the main checkout |

---

## 6. Constraints honoured

- **Live CB1:** not contacted. **`Live Printer/`:** not touched. No flash, no restart, no SSH.
- **GitHub:** two comments were posted across the whole two-task arc (one per authorisation), no labels, no branch deletions, no PR state changes, no other ref pushed. The only ref write was the fast-forward of `refs/heads/master`.
- **No force, no revert, no reset.** The history before `2677732` is exactly as the merges left it.
- **One local docs commit** at the end, not pushed — local `master` stays the private governance branch it has always been.

---

## 7. Residual risk

- **The repo has no CI**, so `3f81f53` is validated by a local run on Windows only (`core.autocrlf` CRLF checkout, tests read with `encoding="utf-8"`). The fix is a dict literal, so platform sensitivity is minimal.
- **History stays mixed** (squash for these six, merge commits before and after). That is the operator's explicit call, not an accident; §3 records it so a future reader does not "fix" it with a rewrite.
- **The test fix is ours, not the author's.** If rpcyan586 later reworks those helpers (e.g. for the `Z_OFFSET_APPLY_PROBE1` follow-up noted in 026 §5), the stub may need to grow — the template currently reads one key, `print_stats.state`.
- **`PRINT_START` now depends on `printer.print_stats.state` at render time**, which is why the stub exists; any future test that renders `PRINT_START` needs the same context. The corrected docstring is the guard against that.

---

## 8. Next

Nothing is pending from this task. `origin/master` is `3f81f53`, the six PRs are closed and answered, and #12 needs no further reply.

Open threads that are *not* mine and were not started: the `Z_OFFSET_APPLY_PROBE1` display bug named in #16 (a future PR, per 026 §5), and Order 6 (toolhead load-cell test macros), still parked behind the operator's H36 wiring check.
