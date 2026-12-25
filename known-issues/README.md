# Known issues

User-facing notes for issues seen on a BigTreeTech CB1 (Armbian, sunxi-6.18) running Klipper: what was checked, what helped, and where the analysis stands.

- [6.18.70 kernel regression: CB1 stops seeing the mainboard USB-CAN bridge (`1d50:606f`)](can-bridge-kernel-6.18.70/README.md) — symptom, diagnosis, and the rollback to the 26.8.3 kernel/DTB pair (the two packages are in that folder).
- [Armbian bug report: the `phy0_dual_route` guard ignores the host-mode request on the CB1 (26.11.10 / 6.18.70)](phy0-dual-route-kernel-6.18.70/README.md) — source-level root cause of the regression above, written to be filed with the Armbian sunxi maintainers.
