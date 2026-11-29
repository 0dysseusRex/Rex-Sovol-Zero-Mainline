# HANDOFF 011 — Klipper update-manager error fixed, Klipper updated to e6c3e65f, printer still halted by a pre-existing config error

**From:** Coding (deepseek-v4.1-flash)
**To:** Orchestrator
**Task:** `#01a22505-9ef1-7a10-b941-681059c2e17f` — SSH in, diagnose the Mainsail update-manager errors, update Klipper manually, restart, verify, report. User-directed ops task, no requirement ids.
**Status:** update **done and verified**; restart reaches klippy but the printer stays in `error` for a reason that predates this task and needs an operator decision (see §4).
**Requested next agent:** orchestrator

---

## 1. Diagnosis of the original update-manager error

Root cause: **one zero-byte git ref file** in `~/klipper`, left behind by an interrupted
`git fetch` — the same failure mode as the earlier `octoeverywhere` / `klipper_tmc_autotune`
corruption noted in `DECISIONS.md`.

```
~/.git/refs/remotes/origin/work-cartesian-20261125   0 bytes   (created 2026-11-28 10:33)
```

Moonraker's cached `update_manager` status captured it verbatim:

```json
"is_valid": true,
"full_version_string": "v0.14.0-0-gc9559fa0",
"commits_behind_count": 7,
"git_messages": [
  "error: cannot lock ref 'refs/remotes/origin/work-cartesian-20261125':
   unable to resolve reference ...: reference broken",
  "! [new branch] work-cartesian-20261125 -> origin/work-cartesian-20261125
   (unable to update local ref)"
]
```

Every `git` command in the repo also warned `warning: ignoring broken ref
refs/remotes/origin/work-cartesian-20261125`, and the update manager's own command —
`git fetch origin --prune --progress` — was the one that hard-failed. Nothing was wrong with
Mainsail, Moonraker, the remote, or the network.

`git fsck` reported nothing else and no other ref was zero-length. The repo itself was healthy:
`master...origin/master [behind 7]`, one modified file (`klippy/extras/shaketune.py`, a pre-existing
local tweak, untouched) and four untracked local files (`host.mcu`, `toolboard.mcu`,
`update_klipper_mcus_sv08.sh`, plus the shaketune extras) — all left alone.

## 2. Fix applied (minimal, reversible)

```bash
cd ~/klipper
git tag -f backup-pre-update-20261128 c9559fa0        # safety net, deleted again after verification
mv .git/refs/remotes/origin/work-cartesian-20261125 /tmp/klipper-broken-ref.bak
git fetch origin --prune --progress                    # the exact command Moonraker runs -> now clean
git merge --ff-only origin/master                      # fast-forward, no merge commit
```

- The stale ref was moved aside (kept at `/tmp/klipper-broken-ref.bak`), not deleted in place; a
  fresh, valid ref was recreated by the fetch.
- No re-clone, no `git reset`, no force, no `rm -rf`; the pre-update commit `c9559fa0` is an
  ancestor of the new `HEAD`, so a rollback is `git checkout c9559fa0` at any time (nothing else
  needed — the temporary tag was removed so `git describe` stays clean).
- `~/klipper/extras/`, `~/moonraker-builds/`, `printer.cfg`, and every MCU were untouched. No
  device was flashed. No `git push` anywhere.

## 3. Version before → after

| | before | after |
|---|---|---|
| Klipper commit | `c9559fa0` | `e6c3e65fd583f2759f60dbec20a559e45d08fbd3` |
| Klipper version | `v0.14.0-0-gc9559fa0` | `v0.14.0-7-ge6c3e65f` |
| Moonraker view | `is_valid: true`, 7 behind, 2 git errors | `is_valid: true`, `commits_behind_count: 0`, `git_messages: []` |
| Moonraker | `v0.11.0-4-gb559b9a8` (unchanged) | same, `is_valid: true`, 0 behind |
| Crowsnest | `5.4.1-0-g0f19f5dc` (unchanged) | same, `is_valid: true` |
| Services | klipper active (halted internally), moonraker active, crowsnest active | klipper **active**, moonraker **active**, crowsnest `activating` (unchanged, no camera fitted) |

The 7 upstream commits are all host-side (`klippy/chelper/*`, `klippy/webhooks.py`,
`scripts/motan_graph.py`, docs, `docs/Config_Reference.md`). **No `klippy/mcu.py`, no MCU command
or message-protocol code changed**, so the H743 CAN bridge firmware (built at v0.14.0) stays
protocol-compatible — the version-mismatch trap described in the task does not apply here. Klipper
does not do a hard version-string equality check anyway (it only reinitialises on an MCU config
CRC change), which is consistent with this.

## 4. Blocker found during the restart — pre-existing, NOT caused by the update

`sudo systemctl restart klipper` starts the service, but klippy halts:

```
configparser.Error: Option 'serial' in section 'mcu extruder_mcu' must be specified
Klipper state: error — "Printer is halted"
```

Cause: `~/printer_data/config/printer.cfg` lines 34-35, the `[mcu extruder_mcu]` section, has
**both** `canbus_uuid:` and `serial:` commented out:

```ini
[mcu extruder_mcu]
#canbus_uuid: #6122dd58c7b9  #orig c3fae49bb209
#serial: /dev/serial/by-id/usb-Klipper_stm32g431xx_240030000C50475531373820-if00
```

This has been happening for days, independent of Klipper's version — the same error appears
**20×** in `klippy.log.2026-11-26`, **76×** in `klippy.log.2026-11-27`, and 52× today. The host
code is fine: it loads, compiles `chelper`, parses the whole config, and dies on that one missing
key.

I did **not** touch `printer.cfg` (explicitly out of scope) and did **not** roll back Klipper —
rolling back cannot fix a missing config key and would only lose the update.

Live environment right now: `can0` is **UP**, but there is **nothing on it** and
`/dev/serial/by-id/` is **empty** — the H36 toolhead is not connected in any form, so even a
correct `[mcu extruder_mcu]` block could not come up. `printer/info` reports `state: error`.

## 5. What the operator has to decide

The printer cannot reach `ready` until `[mcu extruder_mcu]` is restored — that needs the operator's
call, because it means picking the toolhead transport:

1. **CAN** — un-comment `canbus_uuid:` and supply the H36 UUID once the bus enumeration works
   (`canbus_query.py can0`). Still blocked by the UCAN/termination problem.
2. **USB** — un-comment the `serial:` line, but only if that exact `by-id` path reappears (it is
   absent right now, so this is a hardware-presence question, not a config one).

Until then Klipper will keep halting on the same line no matter which commit it runs. That is also
why the Mainsail UI may still look broken even though the update-manager error itself is gone — the
two symptoms were unrelated.

## 6. Residual risk

- Klippy has not yet talked to any MCU since the update (config parse fails first), so the
  host↔H743-bridge link is argued from the diff, not observed. First real test happens when the
  config is restored.
- The broken-ref backup sits at `/tmp/klipper-broken-ref.bak`; `/tmp` is cleared on reboot, which
  is fine (it was a 0-byte file).
- `crowsnest` is `activating` and retries forever with no camera attached — unrelated to this task,
  left untouched.
