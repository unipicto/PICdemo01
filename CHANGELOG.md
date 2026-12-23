# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow
[Semantic Versioning](https://semver.org/): a change to a result in `results/` or to a
board's copper is at least a minor version.

## [Unreleased]

### Changed
- `README.md` says who did the work: designed by an AI agent under the author's direction, who set the goals and the review gates.

## [0.2.0] - 2026-12-22

The supply check no longer works from a list kept by hand. A reader's question, whether the thin supply tracks had
become a rule that runs every time, led to a look at what the rule covers. The check is the one of the successor
project, with this board's own table. No board's copper changed. `results/spice.txt` gains two rows; no figure in
it changed: by the rule above that makes this a minor version. The firmware did not change: its crates stay at
0.1.0 and `firmware/picdemo01-controller.hex` is the image of 0.1.0.

### Added
- `SECURITY.md`: scope, supported versions and private reporting through GitHub.
- `controller/check_supply.py` takes what it must judge from the design: every net the board's project file puts in a
  supply class needs a row or a stated reason. It fails on a net without a row, on a class that names no net and on a
  project file that names no supply class. `check_supply.py controller --drop VNEG` must fail; the workflow runs it.
- The check holds a worst-case current for each path and estimates the temperature rise of the track and of every
  via the whole current must pass (IPC-2221; 35 µm copper and 18 µm plating assumed). It fails above 20 K. The
  committed board passes: tracks at most 11 K, vias at most 8 K.
- The 11 current sources, which are in no class, are found on the board by their sense nets and judged: heat, and the
  resistance of the tracks from the sense resistor to the chip board's bond finger, 0.39 to 0.63 ohm against an
  allowance of 1.0 ohm. `controller/spice_check.py` reaches full scale with that 1.0 ohm in series.
- The check runs in every `./build.sh controller` and in the `check` workflow, not only after a routing run.

### Changed
- The `check` workflow's token is read-only for all jobs.
- `README.md` and `CITATION.cff` carry the Zenodo DOI. The README points to PICdemo02, which continues this
  project, and says that the cooler is an assumed placeholder: the parts list asks for about 8 x 8 mm, which does
  not fit the 4.6 mm notch, and its assumed values fall short of requirement C5.

### Fixed
- `check_supply.py` did not judge the copper between a source and a load closer than 3 mm, and rounded its readings
  up by one 0.05 mm step. `TEC_LX1` and `TEC_LX2` were given as 0.80 mm and are 0.50 mm and 0.60 mm. All still pass.
- Three supply nets were never measured (`VQB`, `VQC`, `VNEG`), and the current sources' rail was measured to the
  amplifiers' supply pins, not to the sense resistors that carry its current. All pass on the committed board.

### Open
- The current sources' feedback is tapped 7 to 25 mm along the track that carries the load current, so that copper
  adds to the sense resistor: the set current is up to 0.63 % low on the 150 mA sources, inside the 2 % of bring-up
  step B10 and six times the resistor's 0.1 %. Reported by the check, not judged; the remedy needs a new routing run.

## [0.1.1] - 2026-12-12

### Fixed
- Zenodo archiving: `.zenodo.json` gives Zenodo one licence for the record (it rejected the
  three-licence list in `CITATION.cff`, so v0.1.0 got no DOI). No design or result changed.

## [0.1.0] - 2026-12-12

Simulated design only: nothing has been fabricated or measured.

### Chip
- InP transceiver layout in Nazca with the demo PDK: two tunable DBR-laser transmitters
  (booster amplifier, Mach-Zehnder modulator, monitor photodiode) and a receiver with an
  amplifier before a four-channel demultiplexer (rev B). KLayout checks for shorts and
  waveguide crossings.

### Simulations
- RF feed: 2D field solution of the coplanar lines; 3D field solution (openEMS) of one
  board-to-carrier bond hop.
- Chip-to-fibre connector model; 10 Gb/s link model with eye diagrams, bit-error curves,
  link budget and a tolerance (Monte Carlo) run, checked against IEEE 802.3 Clause 52 limits.
- Finite-element checks: heat in chip, die and carrier; waveguide modes, bend loss and the
  facet mode mismatch (now in the link budget); junction capacitance of the modulator electrode.
- Circuit checks with ngspice: one current source and the cooler set-point.
- Digital twin: the firmware control logic in the loop with board and chip models.

### Boards
- Chip board rev B with a thin-film carrier and bond list (63 bonds); rule check at zero.
- Controller board rev A: generated 22-page schematic, on-board USB-C programmer and debugger,
  autorouted layout with rule and parity checks at zero, fabrication files. Not reviewed by a
  person.
- 3D assembly of both boards; parts lists with part numbers.

### Firmware
- Embassy (Rust) firmware for the controller's processor: current sources, cooler loop,
  readings, fault shut-off, serial commands. Tests run on a PC; never run on a board.

### Documents
- User guide, requirements with traceability, hardware notes, bring-up procedure,
  application notes; 3D chip view, board renders and a portrait video.
