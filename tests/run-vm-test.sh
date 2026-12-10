#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
#
# Build hid-hori-fvcs for a kernel and run tests/uhid_mapping_test.py in a
# throwaway virtme-ng VM booted with that kernel (no real hardware needed).
#
# Usage: tests/run-vm-test.sh [KERNEL_RELEASE]   (default: uname -r)
# Needs: kernel headers + image for that release, qemu-system-x86, virtme-ng.

set -euo pipefail
cd "$(dirname "$0")/.."

KVER="${1:-$(uname -r)}"
make -C driver KVER="$KVER" -B >/dev/null

kvm=()
[ -w /dev/kvm ] || kvm=(--disable-kvm)

exec vng --run "/boot/vmlinuz-$KVER" "${kvm[@]}" --user root --memory 1G \
	--exec "python3 -I $PWD/tests/uhid_mapping_test.py"
