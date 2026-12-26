# User guide: quick start and command reference

For the evaluation set: the chip board with the chip mounted and bonded, and the controller board plugged
on top. Nothing here has been run on hardware yet (see `docs/bringup.md`, which comes first on a new set).

**Evaluation board notice.** This is a demonstrator for engineering evaluation, not a product. It has no
EMC or safety conformity assessment and comes with no warranty (`LICENSES.md`).
**Laser:** the chip emits invisible infrared light near 1550 nm, simulated at up to about 18 mW before the
facet, and has not been classified. Keep the fibre connected or the facet covered whenever a laser current
is on; never look into the facet or a fibre end. **Static:** the chip and the amplifier die are damaged by
static discharge; use a grounded wrist strap.

## Quick start

1. Plug the 12 V supply (3 A, 5.5 x 2.1 mm plug; the board wires the centre pin as positive, confirm against the jack you fit) into the controller. The probe runs from
   the board, so the supply must be on before USB works.
2. Connect a USB-C cable from the PC to the port marked **DEBUG**. The blue LED lights.
   A new set: load the probe firmware first (`docs/bringup.md` step B7).
3. Open a serial terminal on the port that appears (115 200 baud, 8N1). Switch on local echo: the board
   does not echo. End lines with Enter (CR, LF or both).
4. Type `status`. Reply: `Off`.
5. Set what you need, for example the first transmitter:
   ```
   set GAIN 80
   set SOA 60
   set MZT1 -3.5
   ```
   Each reply is `ok`. Nothing changes yet: set values take effect only while running.
6. `start`. The cooler brings the carrier to 25 °C (`status` says `Cooling`). Once it has held within
   about ±0.1 K for 2 s, the quiet rails switch on and the currents ramp up (full scale in about 1 s).
   `status` says `Running`; the green LED lights.
7. `read` gives one line with the photodiode currents, the thermistor, the bias read-backs and the cooler
   current. `MON` is the first transmitter's monitor photodiode.
8. `stop` switches everything off and keeps the set values; `start` brings them back.

The board's own port **TARGET** is a second serial port with the same commands. It cannot flash the
board. For scripted measurements use `tools/picdemo.py` (Python, see below).

## Commands

One command per line, lower case. Replies are one line.

| Command | What it does | Reply |
|---|---|---|
| `status` | Reports the state | `Off`, `Cooling`, `Running`, or `Fault(<cause>)` |
| `start` | From `Off`: cooler on, then rails and currents once the temperature holds | `ok` |
| `stop` | Everything off; set values kept. A fault stays latched | `ok` |
| `clear` | Leaves a fault for `Off` and sets every value back to zero: set them again on purpose | `ok` |
| `set <name> <value>` | Sets a current (mA) or a bias (V, negative). Takes effect while running, at the ramp rate | `ok`, or `refused: unknown channel`, `refused: above full scale`, `refused: wrong sign` |
| `read` | All read-out inputs and the cooler current; values at most 10 ms old | see below |
| anything else | | `?` |

### Channels for `set`

From `controller/channels.csv`, which the firmware is built from. Suffix `b`: the second transmitter.

| Name | Drives | Unit | Range |
|---|---|---|---|
| `GAIN`, `GAINb` | laser gain section | mA | 0 to 150 |
| `SOA`, `SOAb` | booster amplifier | mA | 0 to 150 |
| `DBRf`, `DBRfb` | front grating (wavelength) | mA | 0 to 50 |
| `DBRr`, `DBRrb` | rear grating (wavelength) | mA | 0 to 50 |
| `PHASE`, `PHASEb` | phase section (fine tuning) | mA | 0 to 20 |
| `RSOA` | receive amplifier on the chip | mA | 0 to 150 |
| `MZT1`, `MZT1b` | modulator DC bias | V | 0 to -8.1 |

Independently of the firmware, each current source is limited by its circuit to 135 % of its full scale.

### `read`

```
MON 1.000 mA, MONb 0.000 mA, PD2 0.000 mA, PD3 0.000 mA, PD4 0.000 mA, NTC 1.250 V, MZT2 -4.000 V, MZT2b -4.000 V, ITEC 0.050 A
```

| Field | Meaning |
|---|---|
| `MON`, `MONb` | monitor photodiode current of transmitter 1 and 2, mA |
| `PD2`, `PD3`, `PD4` | receiver photodiodes 2 to 4, read at DC, mA. PD1 is the fast lane: it feeds the amplifier die and the RF outputs, not the read-out |
| `NTC` | thermistor node: 1.25 V at 25 °C, lower is hotter (10 kΩ thermistor, B about 3950) |
| `MZT2`, `MZT2b` | modulator bias read-back, V; reads about 1 % low (input divider, not corrected) |
| `ITEC` | cooler current, A; positive out of TEC+ |

### Faults

A fault switches every output off at once and latches. The red LED lights. Find the cause, then `clear`
and set the values again.

| Status | Cause | Check |
|---|---|---|
| `Fault(Thermistor)` | thermistor reading below 0.1 V or above 2.45 V: shorted or open | cooler cable to J13, thermistor bond |
| `Fault(TooHot)` | thermistor node below 0.76 V, about 45 °C | cooler polarity, heat sinking of the base plate |
| `Fault(Supply)` | 12 V input outside 10.8 to 13.2 V | the supply and its cable |
| `Fault(HostSilent)` | no command for longer than the host watchdog time | only when the watchdog is on; in the released firmware it is off (`watchdog_ms: 0` in `firmware/src/lib.rs`) and can only be changed by rebuilding |
| `Off` without a `stop`, set values gone | the processor restarted: its watchdog reset it after a halt or a hang of more than 0.5 s, or the supply dipped | set the values and `start` again; if it happens twice, note what was running |

## Board facts

| | |
|---|---|
| Supply | 12 V ±10 % (outside: `Fault(Supply)`), up to 3 A; 5.5 x 2.1 mm barrel jack |
| USB | DEBUG: debug probe and serial port. TARGET: serial port. Both USB 2.0, USB-C. The USB identity is a development test ID (1209:0001) |
| LEDs | blue: probe running. Green: `Running`. Red: a fault is latched |
| Buttons | BOOTSEL and PROBE RESET: only to load the probe firmware |
| Headers | SWD (5-pin, 1.27 mm): external debug probe. UART (3-pin, 2.54 mm): the controller's serial lines. Cable header (2x4, 2.54 mm): cooler and thermistor, to J13 on the chip board |
| Carrier temperature | 25 °C target, ±0.1 K window, fault at about 45 °C |
| Cooler | up to 1.5 A |
| Firmware | `firmware/picdemo01-controller.hex`; flash with `probe-rs download --chip STM32G431CBTx --binary-format hex firmware/picdemo01-controller.hex` |

Not given yet, because nothing has been measured: power consumption, warm-up time, optical output power,
wavelength. `results/summary.md` holds the simulated values.

## Scripted measurements

`tools/picdemo.py` speaks the commands above from Python:

```
python tools/picdemo.py COM5 status
python tools/picdemo.py COM5 li GAIN 0 120 5      # laser power curve: steps GAIN, logs MON, writes li_GAIN.csv
```

See the file's header for its use as a library.
