# SPDX-License-Identifier: GPL-2.0-or-later
KVER ?= $(shell uname -r)
KDIR ?= /lib/modules/$(KVER)/build

all:
	$(MAKE) -C $(KDIR) M=$(CURDIR) modules

debug:
	$(MAKE) -C $(KDIR) M=$(CURDIR) ccflags-y+=-DDEBUG modules

clean:
	$(MAKE) -C $(KDIR) M=$(CURDIR) clean

install: all
	$(MAKE) -C $(KDIR) M=$(CURDIR) modules_install
	depmod -a $(KVER)

load: all
	-rmmod hid_hori_fvcs 2>/dev/null
	insmod hid-hori-fvcs.ko

unload:
	-rmmod hid_hori_fvcs

.PHONY: all debug clean install load unload
