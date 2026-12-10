#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
#
# Collect everything needed to write a Linux driver for the
# HORI Farming Vehicle Control System (HPC-043U), or any other HORI
# (USB vendor 0x0f0d) HID device that is plugged in.
#
# The script only reads. It never sends anything to the device.
#
# Usage:
#   tools/collect-device-info.sh [--vid 0f0d] [--record SECONDS] [--out DIR]
#
#   --record N   also record raw HID reports for N seconds with hid-recorder
#                (package "hid-tools"); operate every control one after the
#                other while it runs. Needs read access to /dev/hidraw*
#                (run with sudo or install the udev rule).
#
# Result: a directory and a .tar.gz next to it. Put the archive into
# captures/ of the repository.

set -euo pipefail

VID="0f0d"
# SYSFS can point to a fake tree for testing the script without hardware
SYSFS="${SYSFS:-/sys}"
RECORD=0
OUT=""

usage() {
	sed -n '4,/^$/{s/^# \{0,1\}//;p}' "$0"
	exit "${1:-0}"
}

while [ $# -gt 0 ]; do
	case "$1" in
	--vid) VID="${2,,}"; shift 2 ;;
	--record) RECORD="$2"; shift 2 ;;
	--out) OUT="$2"; shift 2 ;;
	-h|--help) usage 0 ;;
	*) echo "unknown option: $1" >&2; usage 1 ;;
	esac
done

case "$RECORD" in
''|*[!0-9]*) echo "--record needs a number of seconds" >&2; exit 1 ;;
esac

VID_UPPER="${VID^^}"
STAMP="$(date +%Y%m%d-%H%M%S)"
OUT="${OUT:-hori-device-info-$STAMP}"
mkdir -p "$OUT"

have() { command -v "$1" >/dev/null 2>&1; }

# run CMD... > FILE, never abort the script, note missing tools
run() {
	local file="$1"; shift
	if ! have "$1"; then
		echo "(tool '$1' not installed)" > "$OUT/$file"
		return 0
	fi
	{ echo "\$ $*"; "$@" 2>&1 || echo "(exit code $?)"; } > "$OUT/$file"
}

echo ">> collecting into $OUT"

# --- system --------------------------------------------------------------
{
	echo "date:    $(date -Is)"
	echo "kernel:  $(uname -srvmo)"
	[ -r /etc/os-release ] && grep -E '^(PRETTY_NAME|VERSION_ID)=' /etc/os-release
	echo "user:    uid=$(id -u)"
} > "$OUT/system.txt"

# --- USB -----------------------------------------------------------------
run lsusb.txt lsusb
run lsusb-tree.txt lsusb -tv
run lsusb-verbose.txt lsusb -v -d "$VID:"

found_usb=0
for dev in "$SYSFS"/bus/usb/devices/*; do
	[ -r "$dev/idVendor" ] || continue
	[ "$(cat "$dev/idVendor")" = "$VID" ] || continue
	found_usb=1
	name="usb-$(basename "$dev")"
	mkdir -p "$OUT/usb/$name"
	for attr in idVendor idProduct bcdDevice manufacturer product serial \
		    speed version bNumInterfaces bConfigurationValue bMaxPower; do
		[ -r "$dev/$attr" ] && printf '%s: %s\n' "$attr" "$(cat "$dev/$attr")"
	done > "$OUT/usb/$name/attributes.txt"
	# raw USB descriptors (device + all configurations)
	[ -r "$dev/descriptors" ] && cp "$dev/descriptors" "$OUT/usb/$name/descriptors.bin"
done

# --- HID -----------------------------------------------------------------
found_hid=0
for dev in "$SYSFS"/bus/hid/devices/*; do
	base="$(basename "$dev")"
	# names look like 0003:0F0D:1234.0005
	case "$base" in
	*:"$VID_UPPER":*) ;;
	*) continue ;;
	esac
	found_hid=1
	d="$OUT/hid/$base"
	mkdir -p "$d"

	[ -r "$dev/uevent" ] && cp "$dev/uevent" "$d/uevent.txt"
	if [ -L "$dev/driver" ]; then
		basename "$(readlink -f "$dev/driver")" > "$d/driver.txt"
	else
		echo "(no driver bound)" > "$d/driver.txt"
	fi

	if [ -r "$dev/report_descriptor" ]; then
		cp "$dev/report_descriptor" "$d/report_descriptor.bin"
		{
			echo "size: $(wc -c < "$d/report_descriptor.bin") bytes"
			if have crc32; then echo "crc32: $(crc32 "$d/report_descriptor.bin")"; fi
			echo "sha256: $(sha256sum "$d/report_descriptor.bin" | cut -d' ' -f1)"
			echo
			od -An -tx1 -v "$d/report_descriptor.bin"
		} > "$d/report_descriptor.hex"
		if have hid-decode; then
			hid-decode "$d/report_descriptor.bin" > "$d/report_descriptor.txt" 2>&1 || true
		fi
	fi

	# hidraw and input nodes belonging to this HID device
	ls -1 "$dev/hidraw" 2>/dev/null > "$d/hidraw-nodes.txt" || true
	: > "$d/input-nodes.txt"
	for inp in "$dev"/input/input*; do
		[ -d "$inp" ] || continue
		{
			echo "== $(basename "$inp"): $(cat "$inp/name" 2>/dev/null)"
			for cap in ev key abs rel msc ff; do
				[ -r "$inp/capabilities/$cap" ] &&
					printf '  cap %-3s %s\n' "$cap" "$(cat "$inp/capabilities/$cap")"
			done
			for n in "$inp"/event* "$inp"/js*; do
				[ -e "$n" ] && echo "  node $(basename "$n")"
			done
		} >> "$d/input-nodes.txt"

		for ev in "$inp"/event*; do
			[ -d "$ev" ] || continue
			node="/dev/input/$(basename "$ev")"
			run "hid/$base/udevadm-$(basename "$ev").txt" udevadm info --query=all --name="$node"
			# evtest prints the full capability list (axis ranges, button
			# names) and then waits for events; stop it after 2 s.
			if have evtest && [ -r "$node" ]; then
				timeout 2 evtest "$node" > "$d/evtest-$(basename "$ev").txt" 2>&1 || true
			fi
		done
	done
done

# --- input / kernel ------------------------------------------------------
awk -v vid="$VID" 'BEGIN{RS=""; IGNORECASE=1} $0 ~ ("Vendor=" vid) {print $0 "\n"}' \
	/proc/bus/input/devices > "$OUT/proc-bus-input-devices.txt" 2>/dev/null || true

if dmesg >/dev/null 2>&1; then
	dmesg | grep -iE "hori|$VID|hid|usb" | tail -n 300 > "$OUT/dmesg.txt" || true
else
	echo "(dmesg not readable, run with sudo for kernel log)" > "$OUT/dmesg.txt"
fi

lsmod 2>/dev/null | grep -iE '^(hid|usbhid|hid_generic|hid_hori)' > "$OUT/lsmod.txt" || true

# --- optional raw report recording --------------------------------------
if [ "$RECORD" -gt 0 ]; then
	if ! have hid-recorder; then
		echo "!! --record needs hid-recorder (package hid-tools: pip install hid-tools)" >&2
	else
		nodes=()
		for f in "$OUT"/hid/*/hidraw-nodes.txt; do
			[ -s "$f" ] || continue
			while read -r n; do nodes+=("/dev/$n"); done < "$f"
		done
		if [ "${#nodes[@]}" -eq 0 ]; then
			echo "!! no hidraw node found for vendor $VID" >&2
		else
			echo ">> recording ${nodes[*]} for $RECORD s"
			echo "   Now operate EVERY control one after the other:"
			echo "   wheel full left/right, each pedal, joystick in all directions,"
			echo "   throttle lever, every button once, every rotary knob both ways."
			timeout "$RECORD" hid-recorder "${nodes[@]}" > "$OUT/hid-recording.txt" 2>&1 || true
			echo ">> recording done"
		fi
	fi
fi

# --- summary -------------------------------------------------------------
{
	echo "HORI device info, vendor $VID, $(date -Is)"
	echo
	if [ "$found_usb" -eq 0 ] && [ "$found_hid" -eq 0 ]; then
		echo "NO DEVICE WITH VENDOR $VID FOUND. Is it plugged in?"
	fi
	for f in "$OUT"/usb/*/attributes.txt; do
		[ -r "$f" ] || continue
		echo "USB $(basename "$(dirname "$f")"):"
		sed 's/^/  /' "$f"
	done
	for d in "$OUT"/hid/*; do
		[ -d "$d" ] || continue
		echo "HID $(basename "$d"): driver=$(cat "$d/driver.txt")"
		[ -r "$d/report_descriptor.hex" ] && head -n 3 "$d/report_descriptor.hex" | sed 's/^/  /'
		sed 's/^/  /' "$d/input-nodes.txt"
	done
} > "$OUT/SUMMARY.txt"

cat "$OUT/SUMMARY.txt"

tar -czf "$OUT.tar.gz" "$OUT"
echo
echo ">> done: $OUT.tar.gz"
if [ "$found_usb" -eq 0 ] && [ "$found_hid" -eq 0 ]; then
	exit 2
fi
