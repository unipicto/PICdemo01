# Controller board, rev A

Status: **routed by an autorouter, not reviewed by a person, not ready to order.** The circuit and
schematic are complete and checked against each other; all 404 parts are placed; all 892 connections are
made; KiCad's rule check is at zero in every category. Some supply tracks are still too thin for their
current (table below), so no fabrication files are exported for this board, on purpose. Never built,
never simulated as a circuit.

## What it is

A 4-layer board, 134 x 130 mm overall, that plugs onto the pin headers of the chip board from above.
A 98 x 130 mm block beside the chip board holds every part; a tongue reaches over the chip board and
carries only the five sockets (on the underside) and two screw holes shared with the chip board. The
tongue has an open window over the chip and fibre and a hole for the cooler cable.

The first outline was 70 x 70 mm. The circuit did not fit; the block grew to 98 x 130 mm.

| Block | Parts | What it does |
|---|---|---|
| Power in | barrel jack, two switching regulators, 3.3 V and 5 V linear regulators | 12 V to 5 V, 6 V, 3.3 V |
| Quiet rails | three low-noise regulators, off until enabled | 5 V for the current sources, one rail per transmitter and one for the receive amplifier |
| Negative rails | two charge pumps | about -11 V for the bias amplifiers, -3.3 V for the receive amplifier die |
| Controller | 32-bit microcontroller, USB-C "TARGET" | sequencing, limits, host commands |
| Programmer and debugger | second microcontroller with flash and crystal, USB-C "DEBUG", two buttons | debug access and a serial port to the controller, with nothing else to plug in |
| Set-point converters | four 4-channel, 16-bit | 11 currents, 2 bias voltages |
| Read-out converter | 8-channel, 16-bit | 5 photodiode currents, thermistor, 2 bias read-backs |
| Current sources, 11 | op-amp pair, two transistors, sense resistor each | 150, 50 or 20 mA full scale |
| Photodiode read-out and bias | two quad op-amps | 1 kΩ per photodiode, pads held at -2.5 V; bias 0 to -8.1 V |
| Cooler driver | bidirectional driver, 1.5 A limit | holds the carrier temperature |

Safe states are made by resistors, not by firmware: the quiet rails and the cooler are off until a pin is
driven high, the converters reset to zero, the cooler gives no current while its set pin floats, and each
current source cannot exceed 135 % of its full scale whatever the converter says.

## Programming and debugging

- The probe is powered from the board's 3.3 V, not from the cable: **the 12 V supply must be on.**
- First use of the probe: hold BOOTSEL, press and release PROBE RESET, release BOOTSEL. The "USB DEBUG"
  port then shows a storage drive; copy the open debug-probe firmware file onto it. Pin use follows that
  firmware's standard board file: clock on pin 2, data on pin 3, reset on pin 1, serial on pins 4 and 5.
- After that the PC sees a standard debug probe and a serial port. Any tool that speaks that probe
  protocol can flash and debug the controller.
- A 5-pin header carries the same debug signals for an external probe.
- The controller's own USB port is a serial port only. Its boot pin is tied low: it cannot be flashed
  through that port.

## Files

| File | What |
|---|---|
| `circuit.py` | the circuit as data: every part, pin and net |
| `kisym.py`, `make_schematic.py` | writes the 22-page KiCad schematic and asserts that KiCad's netlist equals `circuit.py` |
| `make_board.py` | places every part and writes the rules: outline keep-outs, track widths per net |
| `autoroute.py` | routes with Freerouting, imports the result, widens supply tracks, checks widths and plane connections |
| `controller.kicad_sch`, `sheets/`, `drawings/schematic.pdf`, `erc.rpt` | schematic, 0 electrical rule violations |
| `controller.kicad_pcb`, `drc.rpt` | the routed board and KiCad's rule check report |
| `drawings/placement.pdf`, `drawings/render_top.png`, `drawings/render_bottom.png` | placement drawing and renders, for review only |
| `bom.csv`, `channels.csv` | bill of materials; channel table shared with the firmware |

## The layout, plainly

- Routed by Freerouting 2.6, a free autorouter, through `autoroute.py`. One run takes about 95 minutes
  and no two runs give the same board; the committed board is one run.
- Checked by KiCad (`drc.rpt`): 0 violations, 0 unconnected items, 0 differences between schematic and
  board, 0 warnings.
- Inner layers are a ground plane and a 3.3 V plane. Every surface pad on those nets has its own via or
  hole within 2.2 mm of track (script check, limit 3 mm).
- Track widths asked for: 0.5 mm on supply rails, 0.8 mm on the 12 V input and the cooler path, 0.15 mm
  elsewhere. Reached: 978 of 1100 mm of supply track at 0.5 mm, 383 of 448 mm of heavy track at 0.8 mm.
  The router keeps a connection at the width of the narrowest pin it starts from; a pass after routing
  cuts supply tracks into 2 mm pieces and widens each as far as the rule check allows.
- A supply-first run (supply nets routed alone, locked, then the rest) was tried and came out worse:
  5 connections open and one short. It was discarded.
- The committed board was routed with the analogue 5 V and the -3.3 V rail in the 0.5 mm class.
  `make_board.py` now gives them ordinary tracks (their load was estimated at tens of mA, not read from
  the data sheets); a new run would differ in that as well.

**Supply paths that are still too thin.** For each load, the widest copper path from its source was
traced; the table gives that path's narrowest width and how much of it is narrower than 0.3 mm. These
must be widened by hand in KiCad before the board is ordered:

| Net | From, to | Narrowest mm | Path mm | Of it below 0.3 mm |
|---|---|---|---|---|
| 5 V | inductor L1 to cooler driver power pins U33.9, U33.11 | 0.15 | 133 | 23 mm |
| 5 V | L1 to cooler driver power pins U33.18, U33.20 | 0.15 | 155 | 38 mm |
| cooler switch node 2 | U33 pins 6, 8, 10 to inductor L4 | 0.15 | 12 to 14 | 10 to 12 mm |
| cooler switch node 1 | U33 pins 19, 21 to inductor L3 (pin 23: 0.5 mm) | 0.15 | 7 to 9 | 2 to 3 mm |
| 12 V | input diode D1 to U31, U32 | 0.15 | 111, 125 | 17 mm |
| quiet rail A | regulator U3 to the op-amps U20 to U24 and the sense resistors | 0.15 | 68 to 183 | 33 to 41 mm |

- The first three rows carry the cooler current, up to 1.5 A. About 0.5 A is what a 0.15 mm outer
  track carries for a 10 K rise, so these would overheat and drop voltage. This alone rules out ordering.
- 12 V to both switching regulators and to U8 is 0.8 mm throughout. The cooler's two output tracks and
  its sense track are 0.8 mm throughout.
- Quiet rail A feeds five current sources (up to 150 mA each); its thin length is spread along the rail.
- Not done: Gerber and drill files (held back for the reason above); the fit check of this board over
  the chip board in `pcb/assembly.py` (does not depend on the tracks; simply not done yet); test points.
- Parts are placed block by block in schematic order, not by a layout engineer: decoupling capacitors
  are near, not necessarily nearest to, their pins. Nobody has looked at return paths, the switching
  regulators' loops or the analogue ground.

## Not verified

- No circuit simulation: stability of the current sources with a laser as load, the cooler loop, and
  what the outputs do while the supply rises and falls. `docs/bringup.md` steps B10, B11 and B14 are
  the checks; do them on dummy loads first.
- Data sheet facts that could not be fetched and are from memory: everything about the -11 V charge pump
  (maximum supply, strapping, capacitor values); what to do with the read-out converter's unused
  auxiliary input; the cooler driver's filter values at its higher switching frequency (it is strapped
  to the lower one, whose values are from the data sheet).
- The 5 V switching regulator uses 10 µH; the data sheet's table value is for a higher input voltage.
- The sockets and the chip board's headers must be chosen as a pair so the boards sit at the height the
  bond wires and cooler cable need. No mating height is fixed yet.
- The debug probe's pins are inputs with weak pull-downs until its firmware runs; pull-ups keep the
  controller's reset and serial input high meanwhile. Not tested.

## Firmware (`firmware/`)

`cargo test` runs 11 tests on a PC: everything off after reset and until `start`; the cooler is enabled
at zero current, then regulates; no laser current before the temperature has held for the settle time;
the rails come on one step before any current; currents ramp at a bounded rate; values beyond full scale
or of the wrong sign are refused; every fault switches everything off, latches, and erases the set
values; a silent host trips the watchdog when it is enabled; the converter gain register is never
written; a 200 000-step random walk never shows a converter code while the rails are off.

Not written: the part that drives the processor's pins (SPI to the converters, the on-chip converter
for the cooler set-point, USB serial), and so no file that can be flashed. It needs the embedded
compiler target installed. The frame format for the set-point converters in `dac_frame` is from memory.
