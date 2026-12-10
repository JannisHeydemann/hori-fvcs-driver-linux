# CLAUDE.md

Native Linux HID kernel driver for the **HORI Farming Vehicle Control System
(HPC-043U)**. Goal: the whole set works on Linux, in native programs and in
Farming Simulator under Proton/Wine, **without Steam Input**.
Built for the owner's own setup; others may use it (DKMS, README), but
nothing is submitted to the mainline kernel, as the problem is too niche.

## Facts that shape everything

- Two USB HID devices, vendor `0x0f0d`. **The product IDs are not measured
  yet.**
  - Wheel + pedals: 8 axes (steering, 2 mini sticks × 2, 3 pedals), 21 buttons.
  - Side panel: 7 axes (joystick X/Y/twist, throttle lever, 3 open), 39 physical
    buttons (38 + mode toggle). HORI says 55, which counts a mode layer of 16.
- No force feedback (spring centring).
- The report descriptors are not measured yet either. Nothing in the driver may
  depend on byte offsets until real descriptors are in `captures/`.
- Details: `docs/FACTSHEET.md`. Hypotheses H1–H9: `docs/PROTOCOL.md`.

## Design decisions (do not undo without a reason)

- **Descriptor and raw reports stay unchanged.** hidraw then shows the device
  exactly as Windows does, so Proton can pass it through (`PROTON_ENABLE_HIDRAW`).
  The kernel feeds the fixed-up descriptor (`report_fixup`) and data modified in
  `raw_event()` to hidraw too, so neither is allowed. `report_fixup` and HID-BPF
  are only a fallback.
- The driver only fixes the evdev mapping with the hid-input hooks
  `input_mapping`, `input_mapped` and `input_configured`:
  - a taken axis or hat code goes to the next free one;
  - Simulation axes hid-input ignores (Clutch) get a code;
  - vendor pages (≥ 0xff00) are not exported (`map_vendor=1` exports them);
  - fuzz and flat are 0 on every axis.
- Keep axis codes in DirectInput order (X Y Z Rx Ry Rz Slider Slider). Wine's SDL
  backend numbers axes by evdev code and keeps at most 8 per device.
- Keep each device within 56 buttons (named codes) and 8 axes. `docs/LIMITS.md`
  has the limits, checked against kernel and Wine source.
- No uinput daemon and no Steam Input as the solution.
- Never send write or config commands to the device until they are understood
  from a capture. Never implement firmware flashing.

## Layout

| Path | What |
|---|---|
| `driver/` | `hid-hori-fvcs.c`, `hid-ids.h`, `Kbuild`, `Makefile`, `dkms.conf` |
| `tools/collect-device-info.sh` | read-only dump of USB/HID descriptors and evdev caps (`SYSFS=` for a fake tree) |
| `tools/fvcs-bind.sh` | bind devices at runtime through `new_id`, while the PIDs are unknown |
| `tests/uhid_mapping_test.py` | uhid replay test; synthetic descriptors for suspicions V1–V5 and a 55-button panel |
| `tests/run-vm-test.sh` | builds the module and runs the test in a virtme-ng VM |
| `udev/70-hori-fvcs.rules` | hidraw `uaccess` for Proton/Wine |
| `docs/` | German docs: PLAN (phases, milestones), RESEARCH (sources), FACTSHEET, PROTOCOL, LIMITS |
| `captures/` | measured device data only, never HORI binaries |

## Commands

```shell
make -C driver [KVER=<release>]                     # build
make -C driver FVCS_WHEEL_PID=0x.. FVCS_PANEL_PID=0x..  # with product IDs
make -C driver clean                                # before committing
tests/run-vm-test.sh [KVER]                         # must end with "0 failure(s)"
perl /usr/src/linux-headers-<ver>/scripts/checkpatch.pl --no-tree --strict -f driver/hid-hori-fvcs.c
shellcheck tools/*.sh tests/*.sh
```

The VM test needs `qemu-system-x86`, `virtme-ng`, `zstd`, and the kernel image,
modules and headers for `KVER` (on Ubuntu 24.04: `linux-image-`,
`linux-modules-`, `linux-headers-6.8.0-*-generic`). It runs without KVM
(`--disable-kvm`) in about 25 s.

## Conventions

- Docs and user-facing text in German; code, comments and commit messages in English.
- Kernel coding style, `checkpatch --strict` clean (a quality bar, no
  mainline submission planned); SPDX `GPL-2.0-or-later` in every file.
- Mark claims in docs as measured, from a capture, or a hypothesis. Do not
  present guesses about the device as facts.
- After every driver change, run the VM test and checkpatch.
- Do not commit build output (`*.ko`, `*.o`, `.*.cmd` …; see `.gitignore`).

## Next steps

1. Owner sends `lsusb` PIDs and `collect-device-info.sh` archives. Then:
   hard-code the PIDs in `hid-ids.h`, narrow the udev rule to them, and add the
   real descriptors as test fixtures.
2. Check suspicions V1–V5 against the real descriptors, and decide the mode
   variant (A: own button numbers, B: mode bit + button).
3. Phase 5: Farming Simulator under Proton (hidraw vs SDL), then config channel
   (Phase 4) from captures of a Windows VM.
