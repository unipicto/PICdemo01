# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow
[Semantic Versioning](https://semver.org/): a change to a result in `results/` or to a
board's copper is at least a minor version.

## [Unreleased]

The open item of 0.2.0 is worked off in copper, with the script of the successor project and this board's own
table. The controller board keeps its revision letter; its fabrication files, 3D model, renders and rule check
report are new. The board was not routed anew: `controller/touchup.py` was run on the committed board. No result
in `results/` and no firmware changed. Nothing was built or measured.

### Added
- `controller/touchup.py`, run at the end of the routing and on the committed board. For each current source it
  gives the feedback tap, and the reference resistor on the rail side, a track of its own to the sense resistor's
  pad, or lays the load's track anew where the tap finds no way; it widens supply tracks in place, drills vias
  larger and lays narrow pours beside what is still thin. KiCad's rule check judges every step, a change it objects
  to is stepped back, and the board file is put back if a finding remains that is not from the script.
- `controller/check_supply.py` judges the feedback tap: it fails where copper shared by tap and load adds more than
  0.1 % to a sense resistor, or where a tap cannot be traced. A new column reports the same on the rail side.
- `EXPORT=1 ./build.sh controller` writes the fabrication files from the board as it is.

### Fixed
- `check_supply.py` traced a current source's tap without regard to the copper layer: a track that passes under a
  surface pad on the other side counted as joined to it. On the board of 0.2.0 one source read 0.03 % low
  (`SOA` 0.50 %, is 0.53 %). Vias now join the layers, and a pad joins only what lies on its own side.

### Changed
- Current sources: tap and load leave the sense resistor's pad on tracks of their own on 10 of 11 sources. The
  copper they shared added up to 0.63 % to the sense resistor and now adds nothing on those ten. Eight load tracks
  were laid anew at 0.15 mm; the longest is 32 mm through 4 vias. The tracks from sense resistor to chip come to
  0.44 to 0.63 ohm of the 1.0 ohm allowed (were 0.39 to 0.63). Five of 11 reference resistors have a track of
  their own to the sense resistor as well.
- Cooler and converters: `TEC_LX1`, `TEC_LX2` and the 6.5 V converter's switch node read 0.80 mm and 5 K (were
  0.50 to 0.60 mm, 8 to 11 K), and the check requires 0.8 mm on them. The 12 V input's single via is of 0.6 mm
  drill, 4 K (was 0.4 mm, 8 K).
- `README.md` says who did the work: designed by an AI agent under the author's direction, who set the goals and the review gates.

### Open
- `PHASEb`'s tap still shares 25 mm of track with the load: 0.13 %, 26 µA at full scale. Its sense pad has one way
  out and the script found no second. The check names it with a limit of its own, 0.15 %.
- `TEC_CS` stays at 0.50 mm and 11 K at 1.5 A: no room to widen it on either side of the board.
- Six reference resistors (`DBRf`, `DBRfb`, `DBRrb`, `GAIN`, `SOA`, `SOAb`) sit in a chain on their rail that feeds
  other parts and were left: an offset of up to 0.21 % of full scale that moves with the other sources' currents.
  Reported by the check, not judged.
- The routing chain with `touchup.py` at its end was not run end to end. The tap limit is a hard gate and the
  script does what the board allows: a new run may fail on a tap it finds no way for.
- The pictures and the video under `images/` were not rendered again; they show the board before this change.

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
