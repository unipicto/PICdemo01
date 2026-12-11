# Controller board, rev A

Status: **routed, every automated check passes, fabrication files exported; not reviewed by a person and
never built.** The circuit and schematic are complete and checked against each other; all 404 parts are
placed; all 892 connections are made; KiCad's rule check is at zero in every category; the high-current
paths are measured and meet their widths. A board laid out by an autorouter should be looked over by
someone who lays out boards before money is spent on it. One current source and the cooler set-point
are simulated with generic part models (below).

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
| `relay.py`, `check_supply.py` | re-lays and pours the thin stretches of the high-current nets; measures the copper from each source to each load |
| `controller.kicad_sch`, `sheets/`, `drawings/schematic.pdf`, `erc.rpt` | schematic, 0 electrical rule violations |
| `controller.kicad_pcb`, `drc.rpt` | the routed board and KiCad's rule check report |
| `drawings/placement.pdf`, `drawings/render_top.png`, `drawings/render_bottom.png` | placement drawing and renders |
| `fit_check.py` | checks the sockets, screw holes and clear area against the chip board |
| `fab/`, `controller.step` | fabrication files and 3D model |
| `bom.csv`, `channels.csv` | bill of materials; channel table shared with the firmware |

## The layout, plainly

- Routed by Freerouting 2.6, a free autorouter, through `autoroute.py`. No two runs give the same board;
  the committed board is one run. Runs took between 3 and 95 minutes.
- Checked by KiCad (`drc.rpt`): 0 violations, 0 unconnected items, 0 differences between schematic and
  board, 0 warnings.
- Inner layers are a ground plane and a 3.3 V plane. Every surface pad on those nets has its own via or
  hole within 2.2 mm of track (script check, limit 3 mm).
- Track widths: 0.5 mm on supply rails, 0.8 mm on the 12 V input and the cooler path, 0.15 mm elsewhere.
- The cooler driver's power pins are laid by rule in `autoroute.py` before the router runs, and locked.
  Its supply and switch pins alternate along both sides of the package; left to the router they shared
  one thin channel (0.2 mm at the narrowest, for up to 1.5 A). Now the ground pins go straight into the
  part's thermal pad, each supply pin drops through a via at its tip to a 0.8 mm track on the bottom
  face that runs to a 10 µF capacitor, and the switch pins run out as fingers into a 0.8 mm bar to the
  inductor.
- After routing, `autoroute.py` widens supply tracks in 2 mm pieces as far as the rule check allows and
  `relay.py` re-lays or pours what is still thin. On the committed run `relay.py` found nothing to do.
- The router sometimes squeezes a signal track below the minimum width through a gap that is too small
  (seen in two of four runs). `autoroute.py` brings such pieces (under 1 mm long) up to the minimum;
  KiCad's rule check then fails on clearance, and the answer is another run.
- Runs took 95 minutes before the cooler driver's pins were laid by rule and 2 to 3 minutes after. Why
  is not established: the analogue 5 V and -3.3 V rails left the wide class at the same time.
- A supply-first run (supply nets routed alone, locked, then the rest) was tried and came out worse.

**Supply paths, measured** by `check_supply.py`: each net's copper (tracks, pads, vias, pours) is drawn
on a 0.05 mm grid and the widest track that fits all the way from source to load is found. The last
1.5 mm at a pin is not judged. Required: 0.5 mm on the three cooler nets.

| Net | From | To | Copper at least this wide all the way, mm |
|---|---|---|---|
| V5 | L1.2 | U33.9 | 0.50 |
| V5 | L1.2 | U33.11 | 0.50 |
| V5 | L1.2 | U33.18 | 0.50 |
| V5 | L1.2 | U33.20 | 0.50 |
| V5 | L1.2 | U33.1 | 0.50 |
| TEC_LX1 | L3.1 | U33.19 | 0.80 |
| TEC_LX1 | L3.1 | U33.21 | 0.80 |
| TEC_LX1 | L3.1 | U33.23 | 0.80 |
| TEC_LX2 | L4.1 | U33.6 | 0.80 |
| TEC_LX2 | L4.1 | U33.8 | 0.80 |
| TEC_LX2 | L4.1 | U33.10 | 0.80 |
| TEC_CS | L3.2 | R168.1 | 0.50 |
| TEC+ | R168.2 | J6.1 | 0.80 |
| TEC+ | R168.2 | J6.2 | 0.80 |
| TEC- | L4.2 | J6.3 | 0.80 |
| TEC- | L4.2 | J6.4 | 0.80 |
| VIN_RAW | J1.1 | D1.2 | 0.80 |
| V5_SW | U1.2 | L1.1 | 0.50 |
| V6_SW | U2.2 | L2.1 | 0.50 |
| +12V | D1.1 | U1.3 | 0.80 |
| +12V | D1.1 | U2.3 | 0.80 |
| +12V | D1.1 | U8.8 | 0.80 |
| +12V | D1.1 | U31.4 | 0.80 |
| +12V | D1.1 | U32.4 | 0.80 |
| V6 | L2.2 | U3.1 | 0.50 |
| V6 | L2.2 | U4.1 | 0.50 |
| V6 | L2.2 | U5.1 | 0.50 |
| VQA | U3.10 | U20.8 | 0.50 |
| VQA | U3.10 | U21.8 | 0.50 |
| VQA | U3.10 | U22.8 | 0.50 |
| VQA | U3.10 | U23.8 | 0.50 |
| VQA | U3.10 | U24.8 | 0.50 |

- Width is not the whole story. The 5 V feed to the cooler driver is 0.5 mm wide over a long path (not
  measured on this board; it was 130 to 155 mm on earlier runs). At 130 mm of 35 µm copper that is about
  0.13 Ω, so about 0.13 V lost at the roughly 1 A the driver draws at full output (estimate: 1.5 A into
  the cooler at up to 3 V, from 5 V).
- Each cooler supply pin reaches the bottom track through one via, 0.25 mm drill; vias are not judged by
  the check. About 0.2 A per pin.
- The analogue 5 V and -3.3 V rails are ordinary 0.15 mm tracks: their load was estimated at tens of mA,
  not read from the data sheets.

**Fit over the chip board** (`fit_check.py`, plan view only): 29 socket pins sit on 5 headers pin for
pin with matching signals, two screw holes line up, and no chip-board part lies under the controller
except the mating headers. The controller leaves three header pins open (R1, R2, TPD) and ties the two
absorber pins (TERM, TERMb) to ground, both as the circuit intends. Heights are not checked.

- Fabrication files: `fab/` (Gerber for 4 copper layers, mask, paste, silk, outline; drill files and
  maps; placement list) and `controller.step`.
- Not done: test points.
- Parts are placed block by block in schematic order, not by a layout engineer: decoupling capacitors
  are near, not necessarily nearest to, their pins. Nobody has looked at return paths, the switching
  regulators' loops or the analogue ground.

## Not verified

- Circuit simulation covers less than it seems. `controller/spice_check.py` runs the 150 mA and the
  20 mA source, as wired in `circuit.py`, into a laser-like diode with the ngspice engine KiCad ships
  (`results/spice.txt`, `results/current_source.png`): set point to current within 0.03 % of
  V x 0.499 / R; 134 % of full scale with the converter wrongly at 5 V; no overshoot on a step, 1 %
  settling in 0.46 ms (set by the 10k / 10n input filter); 1.5 mA at most when the rail switches on with
  the set point at 0. The cooler set-point network: 1.3 ms time constant, and back to 1.5 V (no cooler
  current) with a 10 ms time constant once the converter pin floats. The models are generic (a 350 kHz
  amplifier, level-1 transistors with the data sheets' threshold and capacitance, an ideal rail), so this
  shows the circuit's structure and margins, not the parts' own behaviour. Not simulated: the cooler
  driver's internal current loop (no model of the part), the supply falling, and the bias amplifiers.
  `docs/bringup.md` steps B10, B11 and B14 remain the checks; do them on dummy loads first.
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

`cargo test` runs 13 tests on a PC: everything off after reset and until `start`; the cooler is enabled
at zero current, then regulates; no laser current before the temperature has held for the settle time;
the rails come on one step before any current; currents ramp at a bounded rate; values beyond full scale
or of the wrong sign are refused; every fault switches everything off, latches, and erases the set
values; a silent host trips the watchdog when it is enabled; `read` reports in mA, V and A; the converter gain register is never
written; a 200 000-step random walk never shows a converter code while the rails are off.

`firmware/board/` is the program for the processor, built on the Embassy libraries. Every 10 ms it
reads all eight read-out converter inputs (the thermistor is input 5, counting from 0), the cooler
current and the 12 V monitor, runs one control step, and
writes the 16 set-point outputs, the cooler set-point and the enables, set values before enables. It
answers the commands on both serial ports: the probe's (115 200 baud) and the board's own USB port.
Built: `firmware/picdemo01-controller.hex`, 56 kB of the 128 kB flash. Never run on a board.

- Build: `rustup target add thumbv7em-none-eabihf`, then `cargo build --release` in `firmware/board/`.
  `./build.sh controller` also writes the hex file (needs `rustup component add llvm-tools`).
- Flash through the on-board probe with a tool that speaks its protocol, for example
  `probe-rs download --chip STM32G431CBTx --binary-format hex firmware/picdemo01-controller.hex`.
- From memory, to check against the data sheets at bring-up: the set-point frame in `dac_frame`, the
  read-out converter's channel command (0xC000 + channel x 0x400, result one frame later), SPI mode 1
  for both, and the read-out converter left at its reset range (±10.24 V).
- The thermistor limits in `board/src/main.rs` assume a 10 kΩ thermistor with B about 3950: 25 °C
  target, ±0.1 K window, fault above about 45 °C. The cooler loop gains are not tuned.
- The USB port uses the pid.codes test IDs (1209:0001), fit for development only.
- Serial use: the firmware does not echo what is typed, so switch on local echo in the terminal. A line
  ends with CR, LF or both. The longest `read` reply is 139 characters (a test checks every value at
  the end of its range). The USB port declares itself as a self-powered serial device with an interface
  association, which current Windows, Linux and macOS serve with their built-in driver. Not tried
  with a host: a reply still in flight when the terminal closes is delivered when it opens again.
- `read` answers one line: the five photodiode currents in mA, the thermistor node and the two bias
  read-backs in V, and the cooler current in A (positive out of TEC+), for example
  `MON 1.000 mA, MONb 0.000 mA, PD2 0.000 mA, PD3 0.000 mA, PD4 0.000 mA, NTC 1.250 V, MZT2 -4.000 V, MZT2b -4.000 V, ITEC 0.050 A`.
  The values are at most 10 ms old. The bias read-backs pass 10 kΩ into the converter's input
  (about 1 MΩ), so they read about 1 % low; nothing corrects for that.
