// SPDX-License-Identifier: GPL-2.0-only
/*
 * Cosmo MT6771 GPS channel, passive bring-up only. The installed gpsd rules
 * open gnss-class devices on hotplug, so keep this experimental interface
 * private until we identify the receiver protocol. No transmit or ioctls.
 */
#include <linux/capability.h>
#include <linux/fs.h>
#include <linux/miscdevice.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/poll.h>
#include <linux/rcupdate.h>
#include <linux/uaccess.h>
#include <linux/wait.h>
#include "stp_exp.h"
#include "wmt_exp.h"

static bool allow_open;
module_param(allow_open, bool, 0600);
MODULE_PARM_DESC(allow_open, "Permit privileged read-only opens (off by default)");

static atomic_t opened = ATOMIC_INIT(0);
static DEFINE_MUTEX(reader);
static DECLARE_WAIT_QUEUE_HEAD(events);
static atomic_t pending = ATOMIC_INIT(0);
static bool power_fault;
module_param(power_fault, bool, 0400);

static void gps_rx(void)
{
	atomic_set(&pending, 1);
	wake_up_interruptible(&events);
}

static int gps_open(struct inode *inode, struct file *file)
{
	int ret;

	if (!READ_ONCE(allow_open) || !capable(CAP_SYS_ADMIN) ||
	    (file->f_mode & FMODE_WRITE))
		return -EPERM;
	if (atomic_cmpxchg(&opened, 0, 1))
		return -EBUSY;
	if (power_fault || mtk_wcn_stp_is_ready() != MTK_WCN_BOOL_TRUE) {
		ret = -EHOSTDOWN;
		goto release_slot;
	}
	if (mtk_wcn_wmt_func_on(WMTDRV_TYPE_GPS) != MTK_WCN_BOOL_TRUE) {
		ret = -EIO;
		goto release_slot;
	}
	atomic_set(&pending, 0);
	ret = mtk_wcn_stp_register_event_cb(GPS_TASK_INDX, gps_rx);
	if (ret) {
		if (mtk_wcn_wmt_func_off(WMTDRV_TYPE_GPS) != MTK_WCN_BOOL_TRUE)
			power_fault = true;
		ret = -EIO;
		goto release_slot;
	}
	return nonseekable_open(inode, file);
release_slot:
	atomic_set_release(&opened, 0);
	return ret;
}

static int gps_release(struct inode *inode, struct file *file)
{
	if (mtk_wcn_wmt_func_off(WMTDRV_TYPE_GPS) != MTK_WCN_BOOL_TRUE) {
		power_fault = true;
		pr_err("cosmo_gnss: GPS shutdown unconfirmed\n");
	}
	mtk_wcn_stp_register_event_cb(GPS_TASK_INDX, NULL);
	atomic_set_release(&opened, 0);
	return 0;
}

static ssize_t gps_read(struct file *file, char __user *dst, size_t len,
			loff_t *pos)
{
	u8 buf[512];
	int n;

	if (!len)
		return 0;
	if (mutex_lock_interruptible(&reader))
		return -ERESTARTSYS;
	for (;;) {
		atomic_set(&pending, 0);
		n = mtk_wcn_stp_receive_data(buf, min(len, sizeof(buf)), GPS_TASK_INDX);
		if (n < 0 || n > sizeof(buf)) {
			n = -EIO;
			break;
		}
		if (n) {
			/* A short read can leave more data across the ring boundary. */
			atomic_set(&pending, 1);
			if (copy_to_user(dst, buf, n))
				n = -EFAULT;
			break;
		}
		if (file->f_flags & O_NONBLOCK) {
			n = -EAGAIN;
			break;
		}
		n = wait_event_interruptible(events, atomic_read(&pending));
		if (n)
			break;
	}
	mutex_unlock(&reader);
	return n;
}

static __poll_t gps_poll(struct file *file, poll_table *wait)
{
	poll_wait(file, &events, wait);
	return atomic_read(&pending) ? EPOLLIN | EPOLLRDNORM : 0;
}

static const struct file_operations gps_ops = {
	.owner = THIS_MODULE,
	.open = gps_open,
	.release = gps_release,
	.read = gps_read,
	.poll = gps_poll,
};

static struct miscdevice gps = {
	.minor = MISC_DYNAMIC_MINOR,
	.name = "cosmo-gnss",
	.fops = &gps_ops,
	.mode = 0600,
};

static int __init gps_init(void)
{
	if (!of_machine_is_compatible("mediatek,mt6771") ||
	    !of_machine_is_compatible("planet,cosmo-communicator"))
		return -ENODEV;
	return misc_register(&gps);
}

static void __exit gps_exit(void)
{
	misc_deregister(&gps);
	/* The vendor callback table has no synchronous unregister operation. */
	synchronize_rcu_tasks();
}

module_init(gps_init);
module_exit(gps_exit);
MODULE_DESCRIPTION("Cosmo MT6771 receive-only GPS transport");
MODULE_LICENSE("GPL");
