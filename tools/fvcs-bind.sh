#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
#
# Bind HORI devices (vendor 0x0f0d) to hid-hori-fvcs at runtime, without
# rebuilding the module with their product IDs. Needs root.
#
# Usage: tools/fvcs-bind.sh PID [PID...]     e.g. tools/fvcs-bind.sh 01a2 01a3
#
# The binding lasts until the device is unplugged or the module is
# reloaded. For a permanent setup build the module with
#   make FVCS_WHEEL_PID=0x... FVCS_PANEL_PID=0x...

set -euo pipefail

DRV=hid-hori-fvcs
SYSFS="${SYSFS:-/sys}"
DRVDIR="$SYSFS/bus/hid/drivers/$DRV"

if [ $# -eq 0 ]; then
	sed -n '4,/^$/{s/^# \{0,1\}//;p}' "$0"
	exit 1
fi

if [ ! -d "$DRVDIR" ]; then
	echo "driver $DRV is not loaded (modprobe hid-hori-fvcs or make load)" >&2
	exit 1
fi

bound=0
for arg in "$@"; do
	pid="${arg#0x}"
	pid="${pid,,}"
	case "$pid" in
	[0-9a-f][0-9a-f][0-9a-f][0-9a-f]) ;;
	*) echo "not a 4-digit hex product ID: $arg" >&2; exit 1 ;;
	esac

	# bus 3 = USB; EEXIST just means the ID was added before
	echo "3 0f0d $pid" > "$DRVDIR/new_id" 2>/dev/null || true

	for dev in "$SYSFS"/bus/hid/devices/0003:0F0D:"${pid^^}".*; do
		[ -e "$dev" ] || continue
		name="$(basename "$dev")"
		if [ -L "$dev/driver" ]; then
			cur="$(basename "$(readlink -f "$dev/driver")")"
			if [ "$cur" = "$DRV" ]; then
				echo "$name: already bound to $DRV"
				bound=$((bound + 1))
				continue
			fi
			echo "$name" > "$dev/driver/unbind"
		fi
		echo "$name" > "$DRVDIR/bind"
		echo "$name: bound to $DRV"
		bound=$((bound + 1))
	done
done

if [ "$bound" -eq 0 ]; then
	echo "no matching device found; is it plugged in? (lsusb | grep -i 0f0d)" >&2
	exit 2
fi
