/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef HORI_FVCS_HID_IDS_H
#define HORI_FVCS_HID_IDS_H

#ifndef USB_VENDOR_ID_HORI
#define USB_VENDOR_ID_HORI			0x0f0d
#endif

/*
 * The product IDs of the two devices are not known yet (see
 * docs/FACTSHEET.md). Until they are filled in here, pass them at build
 * time (make FVCS_WHEEL_PID=0x... FVCS_PANEL_PID=0x...) or bind the
 * devices at runtime with tools/fvcs-bind.sh.
 */
#if defined(HORI_FVCS_WHEEL_PID)
#define USB_DEVICE_ID_HORI_FVCS_WHEEL		HORI_FVCS_WHEEL_PID
#endif
#if defined(HORI_FVCS_PANEL_PID)
#define USB_DEVICE_ID_HORI_FVCS_PANEL		HORI_FVCS_PANEL_PID
#endif

#endif
