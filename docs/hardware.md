# Demo board: requirements, architecture and bill of materials

Status: the chip breakout board (bond fingers, RF lines, connectors) is laid out and
checked, with drawings and a 3D assembly in `pcb/`. The drive electronics in the bill of
materials below are specified only: no schematic, no layout, no firmware yet.

All electrical requirements below are derived from `demo_params.py` and
`results/summary.md`. Part numbers appear only in the bill of materials. They are
**candidates chosen from memory of the manufacturers' catalogues: check each against
its current datasheet and availability before ordering.**

## What the board has to do

| Function | Requirement | Derived from |
|---|---|---|
| Laser gain current, 2 channels | 0 to 150 mA, 16-bit setting, noise below 1 µA rms, compliance 2.5 V | operating point 80 mA |
| Amplifier current, 2 channels | 0 to 150 mA, same driver | operating point 60 mA |
| Grating and phase tuning, 6 channels | 0 to 50 mA (front, rear grating), 0 to 20 mA (phase) | tuning curve to 50 mA |
| Modulator arm bias, 2 channels x 2 contacts | -10 to 0 V, 12-bit; quadrature held by a slow loop on the monitor photodiode | transfer curve, Vπ 2.5 to 6 V |
| Modulator RF drive, 2 channels | 2.5 V peak to peak into 50 Ω, 3 dB bandwidth at least 7.5 GHz, from an external pattern generator and driver amplifier | drive swing, bit rate |
| RF termination, 2 channels | 50 Ω thin film behind a DC block, within 2 mm of the bond fingers | electrode model |
| Slow photodiode read-out, 5 inputs (2 monitors, 2 absorbers, test photodiode) | 1 µA to 5 mA, reverse bias 2 V | launch power |
| Fast receiver, 4 photodiodes | transimpedance amplifier, input noise at most 12 pA/√Hz, 7.5 GHz | receiver model |
| Temperature control | 25 to 45 °C set point, ±0.01 K, 1.5 A bidirectional | about 0.7 W chip heat |
| Track-resistance test R1-R2 | 4-wire resistance measurement, 10 mA | layout |
| Host link | USB, text commands; no signal processing of the 10 Gb/s data on the board | - |

## Controller: microcontroller, DSP or DSC

The 10.3125 Gb/s data never passes through the controller: NRZ needs no equaliser or
decoder here, and the pattern generator and error detector are external instruments.
The controller only sets currents and voltages and closes three kinds of slow loops
(temperature, modulator quadrature, laser power), all below 1 kHz.

| Option | Fit |
|---|---|
| Stand-alone DSP | Not needed: no data-rate signal processing on the board. |
| Digital signal controller | Suits the control loops, but its strength (fast PWM power stages) is unused. |
| **32-bit mixed-signal microcontroller with FPU and DSP instructions** | **Chosen.** Covers the loops, has the converters on chip and USB, one free toolchain. |

## Architecture

- **Chip carrier:** the chip is glued to an aluminium-nitride carrier with a thermistor;
  the carrier sits on a thermoelectric cooler in a board cut-out. The east edge of the
  cut-out is open for the ferrule and its seven-lens array.
- **Bonding:** 37 pads (`pads.csv`). DC pads are wire-bonded to gold bond fingers, 0.2 mm wide
  on a 0.45 mm pitch, around the cut-out. The 80 x 70 µm ground-signal-ground pads on 125 µm
  pitch cannot be reached by standard board features: they are bonded to a small
  thin-film ceramic interposer that fans out to 50 Ω grounded coplanar lines on the board.
- **RF lines:** grounded coplanar waveguide on the outer layer to edge-launch
  connectors, 26 to 30 mm long on the rev A board, with via fences near the connectors.
- **Stack-up:** 4 layers, 1.6 mm, outer dielectric 0.2 mm, ENEPIG finish for wire bonding.
  Standard FR-4 was the approved choice; its loss at 7.5 GHz over 30 mm is about 0.6 dB (estimate, not simulated).
- **Power:** one 12 V input; a quiet rail for the current sources, a logic rail, and the
  cooler driver on its own filtered branch.

## Bill of materials

| Ref | Qty | Function | Key specification | Candidate part |
|---|---|---|---|---|
| U1 | 1 | Controller | Arm Cortex-M4F 170 MHz, 5 x 12-bit ADC, 7 DAC channels, USB full speed, LQFP-64 | STM32G474RET6 |
| U2, U3 | 2 | Set-point converters | 8 channels, 16 bit, SPI, internal 2.5 V reference | DAC80508 |
| U4-U8 | 5 | Current-source amplifiers (10 channels) | dual precision op-amp, rail-to-rail, offset below 25 µV | OPA2192 |
| Q1-Q10 | 10 | Current-source pass transistors | P-channel MOSFET, 20 V, 1 A, SOT-23 | generic |
| R1-R10 | 10 | Current sense | 10 Ω (150 mA) or 33 Ω (50 mA), 0.1 %, 25 ppm/K | generic thin film |
| U9 | 1 | Cooler driver | integrated bidirectional controller, 1.5 A, thermistor input | ADN8834 |
| RT1 | 1 | Carrier thermistor | 10 kΩ NTC, 1 %, 0402 | generic |
| TEC1 | 1 | Thermoelectric cooler | about 8 x 8 mm, 3 W at ΔT 30 K, 1.5 A | generic |
| U10, U11 | 2 | Slow photodiode amplifiers | quad low-bias-current op-amp, switched 1 kΩ / 100 kΩ feedback | generic CMOS op-amp |
| U12-U15 | 4 | Fast receiver amplifiers | 10 Gb/s-class limiting transimpedance amplifier, bare die, bonded beside the chip | ONET8551T |
| U16 | 1 | Modulator bias amplifiers | quad op-amp on a -12 V rail, 4 outputs | generic |
| U17 | 1 | Quiet rail regulator | 500 mA, noise below 1 µV rms | LT3045 |
| U18 | 1 | Logic rail | 12 V to 3.3 V buck, 2 A | generic |
| U19 | 1 | Negative rail | inverting charge pump or converter, -12 V, 50 mA | generic |
| J1 | 1 | Host connector | USB Type-C receptacle, USB 2.0 | generic |
| D1 | 1 | USB protection | 2-line ESD array, SOT-23-6 | USBLC6-2SC6 |
| J2, J3, J6, J7 | 4 | Modulator RF in and termination test points | SMA edge-launch for 1.6 mm board, 18 GHz | generic |
| J6-J13 | 8 | Receiver outputs (4 differential pairs) | miniature push-on coaxial, 18 GHz | generic |
| R20, R21 | 2 | RF termination | 50 Ω, thin film, 0402, rated to 20 GHz | generic |
| C20, C21 | 2 | RF DC block | 100 nF broadband, 0402 | generic |
| J14 | 1 | Debug | 10-pin 1.27 mm SWD header | generic |
| J15 | 1 | Power input | 12 V, 3 A | generic |
| X1 | 1 | Interposer | thin-film alumina, 2 ground-signal-ground fan-outs per modulator | custom |
| X2 | 1 | Carrier | aluminium nitride, about 8 x 4 x 0.5 mm, gold top | custom |

## Chip breakout board, rev A (`pcb/`)

A 34 x 60 mm, 4-layer board that carries only what must sit next to the chip. It is
generated by `pcb/make_board.py` from `pads.csv`, so it follows the chip layout.

| Item | Value |
|---|---|
| Chip site | notch 8.0 x 4.6 mm open to the east edge; carrier and cooler sit in it, ferrule points east |
| Bond fingers | 37, 0.2 x 1.0 mm on 0.45 mm pitch, on three sides of the notch |
| RF | 4 grounded coplanar lines, width 0.33 mm, gap 0.25 mm over 0.2 mm dielectric, 50.0 ohm by the project's field solver, to SMA edge connectors |
| DC | every net on 1.27 mm pin headers, ground pin on each side; photodiodes on their own header |
| Cooler, thermistor | 2 x 4 header, 2.54 mm: leads solder to one row, cable plugs on the other; 1 mm tracks |
| Design rules | track and gap 0.15 mm, via 0.5/0.25 mm, copper to edge 0.3 mm |
| Rule check | KiCad 10: 0 violations, 0 unconnected (`pcb/drc.rpt`) |

Files: `photodemo01.kicad_pcb` and `.kicad_pro`, `fab/` (Gerber, drill with drill maps, placement),
`drawings/` (fabrication and assembly PDF at 1:1 on A4, two renders), `photodemo01.step` (board with
connectors), `assembly.step` and `assembly.FCStd` (board, chip, carrier, cooler, lens
ferrule, pedestal and base plate as plain blocks; built and interference-checked by
`pcb/assembly.py`).

Limits of rev A, stated plainly:

- **RF bond wires are about 2 mm long**, four times the 0.5 mm (0.5 nH) assumed in the
  link simulation. Re-running the lumped model with 2 nH gives: electrode bandwidth 7.19
  GHz instead of 7.35 (just under the 7.22 GHz criterion), eye mask margin back to back
  59 % instead of 71 %, and after 40 km 17 % instead of 44 %. The mask still passes, but
  the model has no noise, no jitter and treats the wire as one ideal inductor, so the
  real margin is smaller. The interposer described under Architecture, or a carrier with
  its own coplanar lines, remains the recommended route to 10 Gb/s; rev A as drawn is
  safe for DC bring-up and low-rate tests.
- The return bond of each RF pad lands on a finger with one 0.4 mm via to the ground
  planes; the coplanar ground does not reach the finger row.
- No schematic: nets are the pad names. No 3D field simulation of the connector launch.
- The 50 ohm width assumes relative permittivity 4.3 and ignores solder mask; a board
  maker's impedance service should adjust it.
- The layer stack is in the fabrication notes, not in KiCad's stack-up table.
- The 3D blocks are nominal sizes, not supplier models; the assembly was checked by
  volume intersection (every added part against the board, the connectors and each
  other), not by eye.

## Free CAD tools

- **Board:** KiCad. It is free and open, has an impedance calculator and length tuning
  for the coplanar lines, a 3D viewer with STEP export, and writes Gerber, drill,
  position and drawing files directly.
- **3D assembly:** the STEP file from KiCad, with carrier, cooler, lens ferrule and base
  plate added by a FreeCAD script (`pcb/assembly.py`). The neutral STEP result is then
  imported into Autodesk Fusion by `pcb/fusion_import.py`, sent through Fusion's MCP
  server, which saves the native archive `pcb/assembly.f3d`
  (`pcb/drawings/fusion_assembly.png` is the view from Fusion). Fusion is not free for
  commercial use; the STEP and FreeCAD files are the open route.

## Known gaps

- The receiver photodiode pads sit at the end of on-chip tracks about 1 mm long and are
  plain DC pads. Their effect on a 7.5 GHz receiver is not simulated.
- The simulated receiver sensitivity misses the reference limit by about 1.7 dB
  (`results/summary.md`); the amplifier noise in this table is the value that gives
  that result, not a value that fixes it.
- No thermal simulation: the 0.7 W heat load is a sum of drive currents times assumed
  voltages.
