# Charging stops on a PPS charger

Reference unit, kernel `6.18.58-cosmo`, observed 2026-12-09.

## Symptom

Plugged into a USB PD charger that offers PPS (programmable voltage), the phone
shows "Not charging" and the battery drains, at about 1.5 A in one reading, while
the cable is connected. Unplugging and replugging charges normally for a short time,
then it stops again. Both USB-C ports behave the same. On a source without PPS,
such as a laptop port offering a fixed 5 V / 2 A, it charges normally.

## What the kernel log shows

The same sequence repeats on every attempt (`journalctl -k | grep mt6370-charger`):

```
port type 2: input 3200000 uA, charge 2000000 uA      normal PD charging, 2 A
port type 2: input 3000000 uA, charge 3000000 uA      fast charge raises the charge current to 3 A
PPS start: APDO 5000-11000 mV, 5000 mA (IBUS limit 2580 mA)
port type -1: input 3000000 uA, charge 3000000 uA     the driver sees the port detach
port type -1: input 500000 uA, charge 900000 uA
PPS end: detached
```

`port type -1` means the charger driver no longer sees a source attached. It
happens within seconds of `PPS start`.

## What is and is not established

Established:

- The stop only happens when a PPS session starts.
- In PPS mode the driver sets the charge current to 3 A. This is deliberate: it
  copies the stock Android fast-charge algorithm (see the comment in
  `mt6370_chg_apply_port_limits()` in cosmo-linux618's
  `kernel/delta/drivers/power/supply/mt6370-charger.c`). Outside PPS the battery's
  2 A limit applies.
- Forcing the charge current back to 2 A from userspace within a second of each
  PPS start kept the phone charging (three times, battery 4% to 10%).
- No temperature block or heat limit was active (battery 27 to 34 C).

Not established:

- **Why the port detaches.** The likely cause is the input voltage dropping out
  under the 3 A demand at 5 V. One battery-voltage sample of 4.42 V during a PPS
  session suggested an over-voltage instead, but a cell reaching its voltage limit
  tapers the current; it does not stop and drain. The charger's own status and the
  input voltage were not captured at the moment of a stop.
- Whether it depends on the charger and cable. Their models were not recorded.
- Whether other units are affected. The port's author runs PPS at 3 A without
  this problem.

A second, separate fault appeared in the same log. After moving from the PPS
charger to a non-PPS port, the driver briefly kept the PPS limits
(`port type 3: input 3000000 uA, charge 3000000 uA`, then `PPS off failed: -95`)
before settling at 1.5 A. For a moment it asked 3 A of a 2 A source.

## Workaround without a kernel rebuild

**Status: proposed from the driver source, not yet verified on the PPS charger.**

The charger driver registers as a thermal cooling device named `mt6370-charger`.
Its first heat-limit state does what is wanted here:

- PPS only starts while the state is 0, and a running PPS session ends when the
  state becomes non-zero.
- State 1 caps the charge current at 2.0 A and leaves charging on.

Find the device and set the state, as root:

```sh
for d in /sys/class/thermal/cooling_device*; do
    [ "$(cat "$d/type")" = mt6370-charger ] && CD=$d
done
echo 1 > "$CD/cur_state"
```

The kernel log should show `heat limit: state 0 -> 1`, and no further `PPS start`.

The kernel's thermal governor also drives this device: it raises the state when the
board passes 46 C and lowers it again afterwards, which would return it to 0. To
keep PPS off, a service has to set the state back to 1 whenever it reads 0, and must
never lower a higher state the kernel has set.

Cost: no PPS fast charging. The cell is rated for 2 A, so it charges at the same
rate as on an ordinary wall charger.

Undo: stop the service and `echo 0 > "$CD/cur_state"`.

An earlier workaround polled the charge current once a second and wrote 2 A back
whenever the driver raised it. It works, but it lets each PPS session start and run
at 3 A for up to a second first.

## Proper fix

In the kernel, and to be settled with the cosmo-linux618 author once the cause is
reproduced with the charger status captured:

- cap the PPS charge current at the battery's limit, or find why the input drops at
  PPS start on this unit, and
- end the PPS state on detach before the next source's limits are applied.

To reproduce for a report: on the PPS charger with the workaround off, record at the
moment charging stops the `mt6370-charger` status, health and input current limit,
the battery voltage and current, the source voltage, the surrounding kernel lines,
and the charger and cable models.
