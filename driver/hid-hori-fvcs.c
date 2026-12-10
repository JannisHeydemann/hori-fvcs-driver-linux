// SPDX-License-Identifier: GPL-2.0-or-later
/*
 * HID driver for the HORI Farming Vehicle Control System (HPC-043U)
 *
 * The set is two USB HID devices: the steering wheel with pedals (8 axes,
 * 21 buttons) and the side panel with joystick and throttle lever (7 axes,
 * about 40 buttons). Both are plain HID joysticks, but the generic
 * hid-input mapping loses controls on devices built like these:
 *
 *  - an axis whose usage already appeared in the same input device (two
 *    Sliders, two Dials, ...) is dropped, as only one evdev code exists
 *    per usage;
 *  - a second hat switch is dropped the same way (both want ABS_HAT0X);
 *  - Simulation Controls axes without an evdev code (Clutch, ...) are
 *    ignored;
 *  - fields on vendor-defined usage pages show up as ABS_MISC / BTN_MISC;
 *  - joystick axes get flat = range / 16, a dead zone of about +-56
 *    degrees on a 900 degree wheel for clients that honour it.
 *
 * The driver leaves the report descriptor and the reports untouched, so
 * hidraw (and the hidraw backend of Wine/Proton) sees the device exactly
 * as Windows does. Only the evdev mapping changes:
 *
 *  - usages keep the code hid-input gives them when that code is free;
 *  - an axis that would collide, or that hid-input ignores, gets the next
 *    free code from hori_fvcs_spare_abs[]; a colliding hat switch gets the
 *    next free ABS_HATnX. The spare codes are ascending, so axes moved to
 *    them keep their relative order for SDL and Wine, which number axes
 *    by code;
 *  - fields on vendor-defined pages are not exported (map_vendor=1 does);
 *  - fuzz and flat are 0 on every axis.
 *
 * Copyright (c) 2026 The hori-fvcs-driver-linux authors
 */

#include <linux/hid.h>
#include <linux/input.h>
#include <linux/kernel.h>
#include <linux/module.h>

#include "hid-ids.h"

#define HORI_FVCS_UP_VENDOR	0xff000000	/* usage pages 0xff00-0xffff */

static bool map_vendor;
module_param(map_vendor, bool, 0444);
MODULE_PARM_DESC(map_vendor,
		 "Also export fields on vendor-defined usage pages (default: N)");

/*
 * Codes for axes that have no free code of their own, in ascending order.
 * 0x0b-0x0f and 0x29-0x2d have no name but no special meaning either;
 * ABS_HAT*, ABS_PRESSURE, ABS_DISTANCE, ABS_TILT_*, ABS_TOOL_WIDTH and the
 * multitouch range are left out because udev and libinput treat them as
 * tablet or touch axes.
 */
static const unsigned int hori_fvcs_spare_abs[] = {
	ABS_THROTTLE, ABS_RUDDER, ABS_WHEEL, ABS_GAS, ABS_BRAKE,
	0x0b, 0x0c, 0x0d, 0x0e, 0x0f,
	ABS_MISC, 0x29, 0x2a, 0x2b, 0x2c, 0x2d,
};

static bool hori_fvcs_is_abs_axis(const struct hid_field *field)
{
	return field->report->type == HID_INPUT_REPORT &&
	       (field->flags & HID_MAIN_ITEM_VARIABLE) &&
	       !(field->flags & HID_MAIN_ITEM_RELATIVE) &&
	       field->report_size > 1;
}

static bool hori_fvcs_is_hat(const struct hid_usage *usage)
{
	return usage->hat_min < usage->hat_max || usage->hat_dir;
}

/* Simulation Controls usages hid-input maps on its own */
static bool hori_fvcs_sim_mapped_by_core(unsigned int usage)
{
	switch (usage) {
	case 0xba:	/* Rudder */
	case 0xbb:	/* Throttle */
	case 0xc4:	/* Accelerator */
	case 0xc5:	/* Brake */
	case 0xc8:	/* Steering */
		return true;
	}
	return false;
}

static int hori_fvcs_free_abs(const struct input_dev *input)
{
	unsigned int i;

	for (i = 0; i < ARRAY_SIZE(hori_fvcs_spare_abs); i++)
		if (!test_bit(hori_fvcs_spare_abs[i], input->absbit))
			return hori_fvcs_spare_abs[i];

	return -ENOSPC;
}

static int hori_fvcs_free_hat(const struct input_dev *input)
{
	unsigned int code;

	for (code = ABS_HAT0X; code <= ABS_HAT3X; code += 2)
		if (!test_bit(code, input->absbit) &&
		    !test_bit(code + 1, input->absbit))
			return code;

	return -ENOSPC;
}

static int hori_fvcs_input_mapping(struct hid_device *hdev,
				   struct hid_input *hi,
				   struct hid_field *field,
				   struct hid_usage *usage,
				   unsigned long **bit, int *max)
{
	unsigned int page = usage->hid & HID_USAGE_PAGE;
	int code;

	if (page >= HORI_FVCS_UP_VENDOR)
		return map_vendor ? 0 : -1;

	if (page == HID_UP_SIMULATION && hori_fvcs_is_abs_axis(field) &&
	    !hori_fvcs_sim_mapped_by_core(usage->hid & HID_USAGE)) {
		code = hori_fvcs_free_abs(hi->input);
		if (code < 0) {
			hid_warn(hdev, "no free axis code for usage 0x%08x\n",
				 usage->hid);
			return -1;
		}
		hid_map_usage(hi, usage, bit, max, EV_ABS, code);
		return 1;
	}

	return 0;	/* let hid-input map it, input_mapped() fixes collisions */
}

static int hori_fvcs_input_mapped(struct hid_device *hdev,
				  struct hid_input *hi,
				  struct hid_field *field,
				  struct hid_usage *usage,
				  unsigned long **bit, int *max)
{
	int code;

	if (usage->type != EV_ABS || !test_bit(usage->code, *bit))
		return 0;	/* not an axis, or its code is still free */

	if (hori_fvcs_is_hat(usage))
		code = hori_fvcs_free_hat(hi->input);
	else
		code = hori_fvcs_free_abs(hi->input);

	if (code < 0) {
		hid_warn(hdev, "no free axis code for usage 0x%08x\n",
			 usage->hid);
		return 0;	/* hid-input drops it, as without this driver */
	}

	hid_dbg(hdev, "usage 0x%08x: code 0x%02x taken, using 0x%02x\n",
		usage->hid, usage->code, code);
	usage->code = code;
	return 0;
}

static int hori_fvcs_input_configured(struct hid_device *hdev,
				      struct hid_input *hi)
{
	struct input_dev *input = hi->input;
	unsigned int code;

	if (!input->absinfo)
		return 0;

	for_each_set_bit(code, input->absbit, ABS_CNT) {
		input_abs_set_fuzz(input, code, 0);
		input_abs_set_flat(input, code, 0);
	}

	return 0;
}

static int hori_fvcs_probe(struct hid_device *hdev,
			   const struct hid_device_id *id)
{
	int ret;

	ret = hid_parse(hdev);
	if (ret) {
		hid_err(hdev, "parse failed: %d\n", ret);
		return ret;
	}

	/* hidraw stays: Wine/Proton can pass the unchanged device through */
	ret = hid_hw_start(hdev, HID_CONNECT_DEFAULT);
	if (ret) {
		hid_err(hdev, "hw start failed: %d\n", ret);
		return ret;
	}

	return 0;
}

static const struct hid_device_id hori_fvcs_devices[] = {
#ifdef USB_DEVICE_ID_HORI_FVCS_WHEEL
	{ HID_USB_DEVICE(USB_VENDOR_ID_HORI, USB_DEVICE_ID_HORI_FVCS_WHEEL) },
#endif
#ifdef USB_DEVICE_ID_HORI_FVCS_PANEL
	{ HID_USB_DEVICE(USB_VENDOR_ID_HORI, USB_DEVICE_ID_HORI_FVCS_PANEL) },
#endif
	{ }
};
MODULE_DEVICE_TABLE(hid, hori_fvcs_devices);

static struct hid_driver hori_fvcs_driver = {
	.name			= "hid-hori-fvcs",
	.id_table		= hori_fvcs_devices,
	.probe			= hori_fvcs_probe,
	.input_mapping		= hori_fvcs_input_mapping,
	.input_mapped		= hori_fvcs_input_mapped,
	.input_configured	= hori_fvcs_input_configured,
};
module_hid_driver(hori_fvcs_driver);

MODULE_DESCRIPTION("HID driver for the HORI Farming Vehicle Control System");
MODULE_LICENSE("GPL");
