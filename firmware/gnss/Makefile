# SPDX-License-Identifier: GPL-2.0-only
wcn := $(srctree)/drivers/misc/mediatek-connectivity
ccflags-y += -include $(wcn)/include/wcn_compat.h -I$(wcn)/include
ccflags-y += -I$(wcn)/common/common_main/include -I$(wcn)/common/common_main/linux/include
ccflags-y += -DWMT_IDC_SUPPORT=0 -DMTK_WCN_WMT_STP_EXP_SYMBOL_ABSTRACT
obj-m += cosmo_gnss.o
