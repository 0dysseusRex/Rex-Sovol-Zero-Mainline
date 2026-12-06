# 027 — Six PRs merged, #12 answered, README note pushed

| | |
|---|---|
| **Task** | `01a24d10` (operator **D-20261206b**, explicit GO for these remote writes) |
| **Owner** | Coding |
| **Repo** | `0dysseusRex/Rex-Sovol-Zero-Mainline` (`origin`) |
| **Result** | `origin/master` `0475cca` → **`2677732`**, 7 commits added |
| **Authorised scope** | 6 merges + 1 comment on #12 + 1 README commit/push. Nothing else. |
| **Not done by design** | no force, no revert, no branch deletion, no live CB1 change, no `Live Printer/` change, no flash, no restart |

---

## 1. Bottom line

All six rpcyan586 PRs are **MERGED** in the required order, `#18 → #15 → #14 → #17 → #16 → #12`, each as a squash commit on `master`, each verified before the next one started. PR #12 has a reply saying the Orca ≥ 2.4.1 requirement will be documented, and that documentation is now in `README.md` on `master` (`2677732`). No open PRs remain.

**One finding, outside the authorised scope and therefore not pushed:** on the merged tree the test suite has **3 errors** that did not exist on `master` before the merges and do not exist in any single PR. They are a merge-order artefact — #14 and #16 added tests that render `PRINT_START` with only `params`/`rawparams`, and #12 then made `PRINT_START` read `printer.print_stats.state`. A two-line fix is prepared and was proven in a throwaway worktree (`107 tests OK`), but **it is not committed and not pushed** — §8.

---

## 2. Pre-flight

```
gh --version              → gh 2.x present on the bench
gh api user --jq .login   → 0dysseusRex          (authenticated as the repo owner)
gh api repos/…            → permissions.admin=true, allow_squash_merge=true,
                            allow_merge_commit=true, delete_branch_on_merge=false
gh pr list --state open   → #18 #15 #14 #17 #16 #12, all MERGEABLE / CLEAN
```

No `git push --dry-run` probe was used. `gh` reported **admin** on the repository, so the merges were performed through the API as the owner.

Two facts that changed the shape of the job:

- The six PRs come from a **fork**: `headRepositoryOwner=rpcyan586`, `isCrossRepository=true`. The repository has no rpcyan586 branches to delete, so "no branch deletions unless GitHub does it automatically" is satisfied by construction — `--delete-branch=false` was passed anyway and had nothing to act on.
- Local `master` is not merely behind: it is **58 ahead / 18 behind** (§7.3). A fast-forward to `origin/master` is impossible by design, so the README commit was made on a detached worktree off `origin/master`, not on local `master`.

---

## 3. Merges

`gh pr merge <N> --squash --delete-branch=false`, one at a time, each followed by `git fetch origin` and a tip check before the next.

| Order | PR | Fork head branch | Merge (squash) SHA | Merged at (UTC) | `origin/master` tip after |
|---|---|---|---|---|---|
| 1 | #18 | `fix/max-sensor-hz` | **`20fdb84`** | 20:35:53 | `20fdb84` |
| 2 | #15 | `fix/rear-aux-fan-floor` | **`a9779d9`** | 20:36:01 | `a9779d9` |
| 3 | #14 | `fix/mesh-hot-camera-on` | **`9d14fe0`** | 20:36:07 | `9d14fe0` |
| 4 | #17 | `feat/drop-cooldown-dip` | **`81a15cd`** | 20:36:14 | `81a15cd` |
| 5 | #16 | `feat/nozzle-growth` | **`00d9eaa`** | 20:36:20 | `00d9eaa` |
| 6 | #12 | `fix/chamber-exact-minimum` | **`8d550d3`** | 20:36:29 | `8d550d3` |
| — | README | — | **`2677732`** | 20:38:00 (−07:00) | `2677732` |

Final chain on `origin/master`:

```
2677732 README: note that CHAMBER is set-only since PR #12 and CHAMBER_MIN is needed to wait
8d550d3 chamber: M191 waits for the temperature it is given; CHAMBER sets, CHAMBER_MIN waits (#12)
00d9eaa BED_LOADCELL_Z_OFFSET: this print's touch, plus nozzle growth to the first layer (#16)
81a15cd CLEAN_NOZZLE: drop the bed-touch cooldown to 100 C before the touch (#17)
9d14fe0 PRINT_START: mesh with the heaters held and the camera running (#14)
a9779d9 printer.cfg: rear auxiliary fan floor and tach from measurement (#15)
20fdb84 Raise max_sensor_hz to 6500000 for Zero coils (#18)
0475cca Merge pull request #13 from rpcyan586/feat/chamber-bed-boost
```

No merge needed a rebase and none showed a conflict — as 025 predicted (6/6 clean individually, 15/15 pairwise). Every PR is now `state=MERGED` with the SHA above; `gh pr list --state open` returns **0**.

---

## 4. Deviation — merge style

The task said *"check the repo's merge style from history (earlier PRs were squash-merged): use `gh pr merge --squash` to match"*. The check disagrees with the parenthesis:

- `#13` and `#11` — the two **most recent** PRs, same author — landed as **GitHub merge commits**: `Merge pull request #13 from rpcyan586/feat/chamber-bed-boost`, `Merge pull request #11 from rpcyan586/feat/chamber-nozzle-wait`.
- Earlier ones (`#8`, `#7`, `#6`) are manual merge commits with hand-written subjects.
- Only `#9` was a squash: `Merge PR #9 (squash): M191 exhaust off during wait, stir only while waiting`.

So squash is used in this repo but is not the prevailing style. **I followed the explicit instruction (`--squash`)** rather than inventing a merge-commit history, on the grounds that it (a) has precedent in `#9`, (b) is what was written down, and (c) is not reversible once landed — a merge commit cannot be swapped in afterwards without a revert, and this job forbids force-pushes. GitHub appended `(#NN)` to each squashed subject, so the PR number is still traceable from the log line.

**If #11/#13-style merge commits are the real preference, these six are now fixed in squash form** — flag it and future PRs can be merged with `--merge` instead. I did not ask before starting because the sequence itself was the authorised unit of work and the difference is historical shape only: the six trees on `master` are identical either way.

---

## 5. Comment on #12

Posted **once**, as instructed, after the merge (`20:36:48Z`).

**URL:** https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/pull/12#issuecomment-7464506349

**Verbatim:**

> Merged as `8d550d3` — thanks, and thanks for spelling out the compatibility cost in the description instead of leaving it implicit.
>
> We will put the Orca requirement in the README: `CHAMBER` is now set-only, and anyone who was relying on a bare `CHAMBER` in their start G-code to *wait* should switch that line to `CHAMBER_MIN`. `CHAMBER_MIN` needs OrcaSlicer ≥ 2.4.1 for start-G-code variable support, so the README note will say that explicitly.
>
> Nothing is being asked of you here — no changes needed on your side.

Timing note: the comment is in the future tense ("will put", "will say") and the README commit landed about a minute later. That matches the wording the task asked for. I did **not** post a second "done, here is the SHA" comment, because exactly one reply was authorised; if a closing note is wanted, it is a one-liner and needs a go.

---

## 6. README note

Commit **`2677732`**, on `origin/master`, one file, **+9 lines**, inserted next to the slicer start-gcode block (after "If your slicer profile has no chamber variable, use `CHAMBER=0`." and before the existing `chamber_minimal_temperature` paragraph, which picks up its "described next").

```diff
@@ -259,6 +259,15 @@ END_PRINT

 If your slicer profile has no chamber variable, use `CHAMBER=0`.

+**Upgrade notice: `CHAMBER` alone no longer waits.** Since
+[PR #12](https://github.com/0dysseusRex/Rex-Sovol-Zero-Mainline/pull/12), `CHAMBER`
+only sets the target and nothing else. A start script that passes `CHAMBER` on its
+own used to wait for the chamber, target less the old `ch_wtol` tolerance. It now
+goes straight on to probing and purging, without waiting and without a console
+message. To wait again, pass `CHAMBER_MIN` with the minimum temperature to reach;
+it needs the slicer variable described next, and therefore OrcaSlicer 2.4.1 or
+later.
+
 If your slicer has a minimal chamber temperature (`chamber_minimal_temperature`;
```

Every claim in it was checked against the merged config, not against the PR description alone: `ch_wtol` is the saved variable the pre-#12 `M191` compared against (default 10, and the post-#12 comment says it "is no longer read"); the merged `M141` has no `RESPOND`, and the file's own header says "console output silenced - see PRINT_START", so "without a console message" holds.

Method: `git worktree add --detach .tmp/wt-readme origin/master`, edit, commit, prove `HEAD~1 == origin/master` (FF-safe), `git push origin HEAD:master`, remove the worktree. Nothing was committed to local `master` and no local commit was pushed.

---

## 7. Verification

1. **Per merge:** `git fetch origin` + `git log -1 origin/master` matched the SHA in §3, and the next PR still reported `MERGEABLE`/`CLEAN`. No step was retried or reversed.
2. **Final state:** all six `state=MERGED`, `gh pr list --state open` → `0`, `git ls-remote --heads origin` → `master` + `cursor/cam2-dh-camera-sweep-9589` only (fork heads live in the fork).
3. **Local bench master untouched** — `5d1c1c9`, **58 ahead / 18 behind** `origin/master`. The task asked for "a fresh ff of local master to origin/master": that cannot happen, because local `master` carries 58 local-only governance commits (specs, handoffs, reports) that are never pushed. FF fails; a merge commit or a rebase would rewrite or entangle that history for no benefit, so both were left alone. The bench sees the merged upstream through `origin/master` (`git show origin/master:config/…`). If you *do* want the bench tree updated, the clean move is a throwaway worktree off `origin/master`, not a merge into local `master` — say so and I will do it.
4. **Working tree:** no tracked modification anywhere (only the untracked `.ai`, `.tmp`, `research/`, `wiki-verify/`, `scripts/` files that were already there).
5. **Suite on the merged tree** (`origin/master`@`2677732`, throwaway worktree): `py -3 -m unittest discover -s tests` → **107 tests, 3 errors** (details in §8). With the prepared patch → **107 tests, OK**.

---

## 8. Finding — 3 test errors caused by merge order (NOT fixed, NOT pushed)

This is the one thing that the individual PRs could not have caught.

| Test | File | Why |
|---|---|---|
| `test_print_start.py` (2 tests) | `tests/test_print_start.py:20` | helper renders `PRINT_START` with `params`/`rawparams` only |
| `test_nozzle_growth.py::test_print_start_passes_the_first_layer_temperature` | `tests/test_nozzle_growth.py:144` | renders `PRINT_START` the same way |

`PRINT_START` at merged `master` (`config/Macro.cfg:231`) contains `{% if printer.print_stats.state == "printing" %}`, which **#12 added**. `#14` and `#16` wrote their helpers against the pre-#12 macro, which had no `printer.` reference at all — so its helpers pass, and theirs raise `jinja2.exceptions.UndefinedError: 'printer' is undefined`. #12's own 94-test run was against `master` at `0475cca`, where those two files did not exist yet. Nothing here is a config bug: the printer-side behaviour is fine, only the harness is stale.

Fix (proven to give 107/107, kept in `.tmp/tests-fix.patch`, **not applied anywhere in the repo**):

```diff
--- a/tests/test_print_start.py
+++ b/tests/test_print_start.py
@@ -20,9 +20,11 @@ def print_start(rawparams):
     """PRINT_START reads only its params, so rendering it shows what it sends."""
     config = configparser.RawConfigParser(strict=False, inline_comment_prefixes=(";", "#"))
     config.read(CONFIG_DIR / "Macro.cfg", encoding="utf-8")
+    printer = {"print_stats": {"state": "printing"}}
     params = {key.upper(): value for key, value in re.findall(r"(\w+)=(\S+)", rawparams)}
     out = jinja2.Environment("{%", "%}", "{", "}").from_string(
-        config["gcode_macro PRINT_START"]["gcode"]).render(params=params, rawparams=rawparams)
+        config["gcode_macro PRINT_START"]["gcode"]).render(
+        params=params, rawparams=rawparams, printer=printer)
     return [line.strip() for line in out.splitlines() if line.strip()]

--- a/tests/test_nozzle_growth.py
+++ b/tests/test_nozzle_growth.py
@@ -144,7 +144,8 @@ class TouchOffsetTest(unittest.TestCase):
         config.read(CONFIG_DIR / "Macro.cfg", encoding="utf-8")
         out = jinja2.Environment("{%", "%}", "{", "}").from_string(
             config["gcode_macro PRINT_START"]["gcode"]).render(
-                params={"BED": "100", "HOTEND": "250"}, rawparams="BED=100 HOTEND=250")
+                params={"BED": "100", "HOTEND": "250"}, rawparams="BED=100 HOTEND=250",
+                printer={"print_stats": {"state": "printing"}})
         self.assertIn("BED_LOADCELL_Z_OFFSET TEMP=250.0", [l.strip() for l in out.splitlines()])
```

The helper's docstring ("PRINT_START reads only its params") is now inaccurate and would ideally become "reads its params and the print state". The repo has no CI, so nothing turned red on GitHub — this is only visible to anyone who runs the suite.

**Why not pushed:** the operator's authorisation covers 6 merges + 1 comment + 1 README commit. A seventh commit on `master` is outside it, so it waits for a go. Two reasonable routes: we push this two-line fix, or it is offered to rpcyan586 as a follow-up PR (it is his macro that made the helpers stale).

---

## 9. Residual risk

- **Merge style is now squash** while `#11`/`#13` are merge commits (§4). Historical shape only; the six trees are identical.
- **No CI on the repo**, so nothing was validated by GitHub beyond `MERGEABLE`. Everything in §3 was validated by fetch + SHA comparison, and the suite was run locally on Windows (CRLF via `core.autocrlf`, `tests/` reads with `encoding="utf-8"`).
- **The merged config was not exercised on the live CB1** — per branch policy the diverged live config stays untouched, so `origin/master`'s `config/` is the distribution template, not the machine.
- **The test regression is live on `master`** until someone pushes the §8 patch. It breaks nothing at runtime.
- **The README note is prose about `ch_wtol` and `M141` silence**; both were checked against the merged files, but the note assumes a reader upgrading from a pre-#12 copy, which is the intended audience.
- `#12`'s comment is future-tense about a README that already exists (§5). Harmless, but visible.

---

## 10. Deviations, in one place

1. **Squash** used although history shows merge commits for `#11`/`#13` (§4) — followed the explicit instruction; unrecoverable without a revert.
2. **Local `master` not fast-forwarded** (§7.3) — impossible (58 ahead); left untouched rather than merged or rebased, nothing pushed.
3. **Branch deletion moot** — fork PRs, no head branches in this repo (§2).
4. **#12 reply is future-tense** relative to the README commit that followed a minute later; no second comment posted (§5).
5. **Test regression found and diagnosed but left unfixed** (§8) — outside the authorised write scope.

---

## 11. Next

- **Decision needed (§8):** push the two-line test fix to `master`, or hand it to rpcyan586. Nothing else is pending from this task.
- Nothing was touched on the live CB1; the diverged config, `Live Printer/` and the toolhead wiring check are exactly as they were.
- Order 6 (toolhead load-cell test macros) stays parked behind the operator's H36 wiring check.
