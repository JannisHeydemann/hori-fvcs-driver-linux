#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""
Replay test for hid-hori-fvcs: creates virtual HID devices through
/dev/uhid and compares the evdev view under hid-generic with the view
under hid-hori-fvcs.

The report descriptors below are SYNTHETIC. They are not the descriptors
of the real HORI devices (those are not measured yet, see
docs/FACTSHEET.md). Each one is built to contain one of the suspected
problems V1-V5 from the fact sheet:

  wheel_gd   8 axes X Y Z Rx Ry Rz Slider Slider (V1), two hat switches
             (V3), 21 buttons, a vendor-defined application collection
             with an input report like HORI's config channel (V4)
  wheel_sim  steering/pedals on the Simulation page incl. Clutch (V2)
  panel      7 axes X Y Rz Slider Slider Slider Dial (V1), 2 hats, 40 buttons
  panel_mode same with 55 buttons, in case the panel's mode layer is
             reported as button numbers of its own (docs/FACTSHEET.md)

Must run as root inside a throwaway VM (tests/run-vm-test.sh), because it
creates HID devices and loads a kernel module.
"""

import fcntl
import glob
import os
import struct
import subprocess
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULE = os.path.join(REPO, "driver", "hid-hori-fvcs.ko")
BIND = os.path.join(REPO, "tools", "fvcs-bind.sh")

VID = 0x0F0D
BUS_USB = 3

# --- evdev constants --------------------------------------------------------
ABS_NAMES = {
    0x00: "X", 0x01: "Y", 0x02: "Z", 0x03: "RX", 0x04: "RY", 0x05: "RZ",
    0x06: "THROTTLE", 0x07: "RUDDER", 0x08: "WHEEL", 0x09: "GAS",
    0x0A: "BRAKE", 0x10: "HAT0X", 0x11: "HAT0Y", 0x12: "HAT1X",
    0x13: "HAT1Y", 0x28: "MISC",
}
BTN_TRIGGER = 0x120
BTN_TRIGGER_HAPPY1 = 0x2C0


def abs_name(code):
    return ABS_NAMES.get(code, "0x%02x" % code)


def _ioc(direction, nr, size):
    return (direction << 30) | (size << 16) | (ord("E") << 8) | nr


def eviocgabs(code):
    return _ioc(2, 0x40 + code, 24)


def eviocgkey(length):
    return _ioc(2, 0x18, length)


# --- HID report descriptor builder ------------------------------------------
def _item(tag, typ, value, signed=False):
    if value is None:
        return bytes([(tag << 4) | (typ << 2)])
    for size, code in ((1, 1), (2, 2), (4, 3)):
        lo, hi = (-(1 << (8 * size - 1)), (1 << (8 * size - 1)) - 1) if signed \
            else (0, (1 << (8 * size)) - 1)
        if signed and lo <= value <= hi or not signed and 0 <= value <= hi:
            return bytes([(tag << 4) | (typ << 2) | code]) + \
                value.to_bytes(size, "little", signed=signed)
    raise ValueError(value)


def main_(tag, v=None):
    return _item(tag, 0, v)


def glob_(tag, v, signed=False):
    return _item(tag, 1, v, signed)


def local(tag, v):
    return _item(tag, 2, v)


def usage_page(p): return glob_(0x0, p)
def logical(lo, hi): return glob_(0x1, lo, True) + glob_(0x2, hi, True)
def physical(lo, hi): return glob_(0x3, lo, True) + glob_(0x4, hi, True)
def unit(u): return glob_(0x6, u)
def size(s): return glob_(0x7, s)
def report_id(i): return glob_(0x8, i)
def count(c): return glob_(0x9, c)
def usage(u): return local(0x0, u)
def usage_min(u): return local(0x1, u)
def usage_max(u): return local(0x2, u)
def input_(f): return main_(0x8, f)
def output(f): return main_(0x9, f)
def collection(c): return main_(0xA, c)
def end(): return main_(0xC)


GD, SIM, BUTTON = 0x01, 0x02, 0x09
GD_JOYSTICK, GD_X, GD_Y, GD_Z, GD_RX, GD_RY, GD_RZ = 0x04, 0x30, 0x31, 0x32, 0x33, 0x34, 0x35
GD_SLIDER, GD_DIAL, GD_HAT = 0x36, 0x37, 0x39
SIM_STEERING, SIM_ACCEL, SIM_BRAKE, SIM_CLUTCH = 0xC8, 0xC4, 0xC5, 0xC6
DATA_VAR_ABS, CONST, DATA_VAR_ABS_NULL = 0x02, 0x01, 0x42


def hats(n):
    d = b""
    for _ in range(n):
        d += usage_page(GD) + usage(GD_HAT) + logical(0, 7) + physical(0, 315) + \
            unit(0x14) + size(4) + count(1) + input_(DATA_VAR_ABS_NULL)
    return d + unit(0) + physical(0, 0)


def buttons(n):
    d = usage_page(BUTTON) + usage_min(1) + usage_max(n) + logical(0, 1) + \
        size(1) + count(n) + input_(DATA_VAR_ABS)
    pad = (8 - n % 8) % 8
    if pad:
        d += size(1) + count(pad) + input_(CONST)
    return d


def axes(page, usages):
    d = usage_page(page)
    for u in usages:
        d += usage(u)
    return d + logical(0, 65535) + size(16) + count(len(usages)) + input_(DATA_VAR_ABS)


def vendor_channel():
    # like the 0x20/0x21 vendor collections of HORI's Truck Control System
    return usage_page(0xFF20) + usage(0x01) + collection(0x01) + report_id(0x20) + \
        usage(0x01) + logical(0, 255) + size(8) + count(31) + input_(DATA_VAR_ABS) + \
        usage(0x01) + output(DATA_VAR_ABS) + end()


def joystick(body):
    return usage_page(GD) + usage(GD_JOYSTICK) + collection(0x01) + report_id(1) + body + end()


DEVICES = {
    "wheel_gd": {
        "pid": 0xFC01,
        "rdesc": joystick(hats(2) + buttons(21) + axes(GD, [GD_X, GD_Y, GD_Z, GD_RX, GD_RY, GD_RZ,
                                                            GD_SLIDER, GD_SLIDER])) + vendor_channel(),
        "layout": ("hats", 2, "buttons", 21, "axes", 8),
        "axes": ["X", "Y", "Z", "RX", "RY", "RZ", "Slider", "Slider"],
    },
    "wheel_sim": {
        "pid": 0xFC02,
        "rdesc": joystick(axes(SIM, [SIM_STEERING, SIM_ACCEL, SIM_BRAKE, SIM_CLUTCH]) +
                          axes(GD, [GD_X, GD_Y, GD_RX, GD_RY]) + buttons(21)),
        "layout": ("axes", 8, "buttons", 21),
        "axes": ["Steering", "Accelerator", "Brake", "Clutch", "X", "Y", "RX", "RY"],
    },
    "panel": {
        "pid": 0xFC03,
        "rdesc": joystick(hats(2) + buttons(40) + axes(GD, [GD_X, GD_Y, GD_RZ, GD_SLIDER, GD_SLIDER,
                                                            GD_SLIDER, GD_DIAL])),
        "layout": ("hats", 2, "buttons", 40, "axes", 7),
        "axes": ["X", "Y", "RZ", "Slider", "Slider", "Slider", "Dial"],
    },
    # mode layer reported as own button numbers: 39 physical + 16 = 55
    "panel_mode": {
        "pid": 0xFC04,
        "rdesc": joystick(hats(2) + buttons(55) + axes(GD, [GD_X, GD_Y, GD_RZ, GD_SLIDER, GD_SLIDER,
                                                            GD_SLIDER, GD_DIAL])),
        "layout": ("hats", 2, "buttons", 55, "axes", 7),
        "axes": ["X", "Y", "RZ", "Slider", "Slider", "Slider", "Dial"],
    },
}

# expected evdev axis for every descriptor axis under hid-hori-fvcs, in order
EXPECTED_AXES = {
    "wheel_gd": ["X", "Y", "Z", "RX", "RY", "RZ", "THROTTLE", "RUDDER"],
    "wheel_sim": ["WHEEL", "GAS", "BRAKE", "THROTTLE", "X", "Y", "RX", "RY"],
    "panel": ["X", "Y", "RZ", "THROTTLE", "RUDDER", "WHEEL", "GAS"],
    "panel_mode": ["X", "Y", "RZ", "THROTTLE", "RUDDER", "WHEEL", "GAS"],
}


def build_report(layout, hat_values, button_set, axis_values):
    """Pack report 1 following the field order of the synthetic descriptor."""
    bits, nbits = 0, 0
    out = bytearray([1])

    def put(value, width):
        nonlocal bits, nbits
        bits |= value << nbits
        nbits += width

    it = iter(layout)
    for kind, n in zip(it, it):
        if kind == "hats":
            for i in range(n):
                put(hat_values[i], 4)
        elif kind == "buttons":
            for b in range(1, n + 1):
                put(1 if b in button_set else 0, 1)
            put(0, (8 - n % 8) % 8)
        elif kind == "axes":
            for v in axis_values:
                put(v, 16)
    out += bits.to_bytes(nbits // 8, "little")
    return bytes(out)


# --- uhid -------------------------------------------------------------------
UHID_DESTROY, UHID_CREATE2, UHID_INPUT2 = 1, 11, 12
UHID_EVENT_SIZE = 4 + 4372


class UHid:
    def __init__(self, name, pid, rdesc):
        self.fd = os.open("/dev/uhid", os.O_RDWR | os.O_CLOEXEC)
        self.pid = pid
        ev = struct.pack("<I128s64s64sHHIIII4096s", UHID_CREATE2,
                         name.encode(), b"uhid-test/" + name.encode(), b"",
                         len(rdesc), BUS_USB, VID, pid, 0x0100, 0, rdesc)
        os.write(self.fd, ev.ljust(UHID_EVENT_SIZE, b"\0"))

    def send(self, data):
        ev = struct.pack("<IH", UHID_INPUT2, len(data)) + data
        os.write(self.fd, ev.ljust(UHID_EVENT_SIZE, b"\0"))

    def destroy(self):
        os.write(self.fd, struct.pack("<I", UHID_DESTROY).ljust(UHID_EVENT_SIZE, b"\0"))
        os.close(self.fd)


def hid_dir(pid):
    for _ in range(100):
        found = glob.glob("/sys/bus/hid/devices/0003:0F0D:%04X.*" % pid)
        if found:
            return found[0]
        time.sleep(0.05)
    raise RuntimeError("HID device %04x did not appear" % pid)


def wait_inputs(hdir, driver):
    for _ in range(100):
        drv = os.path.realpath(os.path.join(hdir, "driver"))
        inputs = sorted(glob.glob(os.path.join(hdir, "input", "input*")))
        events = [glob.glob(os.path.join(i, "event*")) for i in inputs]
        if os.path.basename(drv) == driver and inputs and all(events):
            return [(os.path.basename(i), "/dev/input/" + os.path.basename(e[0]))
                    for i, e in zip(inputs, events)]
        time.sleep(0.05)
    raise RuntimeError("%s: no input device bound to %s" % (hdir, driver))


def caps(hdir, inputs):
    """Per input device: set of ABS codes, number of keys, flat per axis."""
    result = []
    for inp, node in inputs:
        base = os.path.join(hdir, "input", inp, "capabilities")

        def bitmask(name):
            words = open(os.path.join(base, name)).read().split()
            value = 0
            for w in words:
                value = (value << 64) | int(w, 16)
            return {i for i in range(value.bit_length()) if value >> i & 1}

        absbits = bitmask("abs")
        keys = bitmask("key")
        fd = os.open(node, os.O_RDONLY)
        flat = {}
        for code in absbits:
            buf = bytearray(24)
            fcntl.ioctl(fd, eviocgabs(code), buf)
            flat[code] = struct.unpack("<6i", buf)[4]
        os.close(fd)
        result.append({"node": node, "abs": absbits, "keys": keys, "flat": flat})
    return result


def axis_codes(cap):
    return sorted(c for c in cap["abs"] if not 0x10 <= c <= 0x17)


def hat_codes(cap):
    return sorted(c for c in cap["abs"] if 0x10 <= c <= 0x17)


def describe(name, devcaps):
    lines = []
    for i, c in enumerate(devcaps):
        lines.append("  input %d: %d axes [%s], hats [%s], %d buttons, flat %s" % (
            i, len(axis_codes(c)), " ".join(abs_name(a) for a in axis_codes(c)),
            " ".join(abs_name(a) for a in hat_codes(c)), len(c["keys"]),
            sorted(set(c["flat"].values()))))
    return "%s:\n%s" % (name, "\n".join(lines))


def read_state(node, codes, keys):
    fd = os.open(node, os.O_RDONLY)
    values = {}
    for code in codes:
        buf = bytearray(24)
        fcntl.ioctl(fd, eviocgabs(code), buf)
        values[code] = struct.unpack("<6i", buf)[0]
    kbuf = bytearray(96)
    fcntl.ioctl(fd, eviocgkey(len(kbuf)), kbuf)
    pressed = {k for k in keys if kbuf[k // 8] >> (k % 8) & 1}
    os.close(fd)
    return values, pressed


def run(cmd):
    print("$ " + " ".join(cmd))
    res = subprocess.run(cmd, capture_output=True, text=True)
    sys.stdout.write(res.stdout + res.stderr)
    if res.returncode:
        raise RuntimeError("command failed: %s" % cmd)


def phase(driver):
    devs = {n: UHid("HORI FVCS test " + n, d["pid"], d["rdesc"]) for n, d in DEVICES.items()}
    try:
        if driver == "hid-hori-fvcs":
            run([BIND] + ["%04x" % d["pid"] for d in DEVICES.values()])
        out = {}
        for n, d in DEVICES.items():
            hdir = hid_dir(d["pid"])
            out[n] = (hdir, wait_inputs(hdir, driver))
            out[n] = (hdir, out[n][1], caps(hdir, out[n][1]))
        return devs, out
    except Exception:
        for u in devs.values():
            u.destroy()
        raise


def main():
    failures = []

    def check(cond, msg):
        print(("  ok   " if cond else "  FAIL ") + msg)
        if not cond:
            failures.append(msg)

    run(["modprobe", "uhid"])
    if os.path.isdir("/sys/module/hid_hori_fvcs"):
        run(["rmmod", "hid_hori_fvcs"])

    print("\n=== hid-generic (without the driver) ===")
    devs, generic = phase("hid-generic")
    for n in DEVICES:
        print(describe(n, generic[n][2]))
    for u in devs.values():
        u.destroy()
    time.sleep(0.3)

    print("\n=== hid-hori-fvcs ===")
    run(["insmod", MODULE])
    devs, ours = phase("hid-hori-fvcs")
    for n in DEVICES:
        print(describe(n, ours[n][2]))

    print("\n=== checks ===")
    gen_axes = {n: sum(len(axis_codes(c)) for c in generic[n][2]) for n in DEVICES}
    print("hid-generic baseline (shows the problem the driver fixes):")
    check(gen_axes["wheel_gd"] < 8 or len(generic["wheel_gd"][2]) > 1,
          "wheel_gd under hid-generic loses an axis or gets an extra input device")
    check(gen_axes["wheel_sim"] < 8, "wheel_sim under hid-generic loses the clutch")
    check(gen_axes["panel"] < 7, "panel under hid-generic loses sliders")

    print("hid-hori-fvcs:")
    for n, d in DEVICES.items():
        hdir, inputs, cp = ours[n]
        check(len(cp) == 1, "%s: exactly one input device" % n)
        c = cp[0]
        names = [abs_name(a) for a in axis_codes(c)]
        check(len(names) == len(d["axes"]),
              "%s: all %d axes present (%s)" % (n, len(d["axes"]), " ".join(names)))
        nhats = dict(zip(d["layout"][::2], d["layout"][1::2])).get("hats", 0)
        check(len(hat_codes(c)) == 2 * nhats, "%s: %d hat switches" % (n, nhats))
        nbtn = dict(zip(d["layout"][::2], d["layout"][1::2]))["buttons"]
        check(len(c["keys"]) == nbtn, "%s: %d buttons" % (n, nbtn))
        unnamed = [k for k in c["keys"] if k > 0x2E7]
        check(not unnamed, "%s: all buttons have named codes (<= BTN_TRIGGER_HAPPY40)" % n)
        check(0x28 not in c["abs"], "%s: no ABS_MISC from vendor fields" % n)
        check(set(c["flat"].values()) == {0}, "%s: flat 0 on every axis" % n)

        # every axis must deliver its own value
        axis_vals = [1000 * (i + 1) + 7 for i in range(len(d["axes"]))]
        hat_vals = [2, 4]                      # right, down
        btns = {1, nbtn}
        devs[n].send(build_report(d["layout"], hat_vals, btns, axis_vals))
        time.sleep(0.2)
        codes = sorted(c["abs"])
        values, pressed = read_state(inputs[0][1], codes, c["keys"])
        name_to_code = {abs_name(a): a for a in codes}
        for i, ev_name in enumerate(EXPECTED_AXES[n]):
            code = name_to_code.get(ev_name)
            got = values.get(code)
            check(got == axis_vals[i], "%s: %s -> ABS_%s = %s (expected %d)" % (
                n, d["axes"][i], ev_name, got, axis_vals[i]))
        if nhats:
            check((values.get(0x10), values.get(0x11)) == (1, 0), "%s: hat 1 right" % n)
            check((values.get(0x12), values.get(0x13)) == (0, 1), "%s: hat 2 down" % n)
        last = BTN_TRIGGER + nbtn - 1 if nbtn <= 16 else BTN_TRIGGER_HAPPY1 + nbtn - 17
        check(pressed == {BTN_TRIGGER, last}, "%s: buttons 1 and %d pressed (%s)" % (
            n, nbtn, sorted(hex(k) for k in pressed)))

        # hidraw must still show the unchanged descriptor
        raws = glob.glob(os.path.join(hdir, "hidraw", "hidraw*"))
        rd = open(os.path.join(hdir, "report_descriptor"), "rb").read()
        check(rd == d["rdesc"] and len(raws) == 1,
              "%s: hidraw node present, descriptor unchanged" % n)

    for u in devs.values():
        u.destroy()
    run(["rmmod", "hid_hori_fvcs"])

    print("\n%d failure(s)" % len(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
