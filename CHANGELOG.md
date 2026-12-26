# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow
[Semantic Versioning](https://semver.org/): a change to a result in `results/` or to a
board's copper is at least a minor version.

## [Unreleased]

The open item of 0.2.0 and what it brought to light are worked off in copper, with the script of the successor project and this board's own
table. The controller board keeps its revision letter; its fabrication files, 3D model, renders and rule check
report are new. The board was not routed anew: `controller/touchup.py` was run on the committed board. No result
in `results/` changed. The firmware image is new: it starts the processor's watchdog (see Fixed). Nothing was
built or measured.

### Added
- `controller/touchup.py`, run at the end of the routing and on the committed board. For each current source it
  gives the feedback tap, and the reference resistor on the rail side, a track of its own to the sense resistor's
  pad. A tap that finds no way there may join the load's track close to the pad; failing that the load's track is
  laid anew. The cooler driver's two sense pins get a track of their own to the cooler's sense resistor in the
  same way. Where a net passes through the pad of a reference resistor, or of such a pin, the net is led past
  the pad first. The script also widens supply tracks in place, drills vias larger and lays narrow pours beside
  what is still thin, none over a sense pin's own track. KiCad's rule check judges every step, a change it
  objects to is stepped back, and the board file is put back if a finding remains that is not from the script.
- `controller/check_supply.py` judges the feedback tap and the rail: it fails where copper shared with a load adds
  more than 0.1 % to a sense resistor on the tap's side, or moves a source by more than 0.1 % of full scale on
  the rail's side, or where either cannot be traced. On the board of 0.2.0 it finds 11 taps and 3 rails.
  Copper of one net that lies closer than the 0.15 mm gap rule without touching counts as joined, at the point
  that hurts most: the rule check holds that gap between nets only, and a fabricator may close it.
- `controller/check_supply.py` judges the cooler driver's two sense pins. It finds them on the board, as the IC
  pins on either net of a resistor whose value is given in milliohms. With the resistor's pad taken away, a pin's
  copper must hold no other pad, and no other copper of its net, pours included, may lie within 0.15 mm of it;
  a pin with no track to the pad fails too. Both pins pass on the committed board. Tried by hand on earlier
  boards: the board of 0.2.0 fails on `CS` (two pads hang on the pin's track), the board with the first pours
  fails on the pour and on nothing else, and a new routing before its re-lay and touch-up steps fails on both.
  Every run also tries the row itself: on each pin that passes, a track to another pad of the net, a loose stub
  0.1 mm beside the pin's track and a pour over it are put on the board in memory, one at a time, and the run
  stops unless each is found. With the pour test, the close-copper test or the walk over pads taken out of the
  script, it stops.
- `EXPORT=1 ./build.sh controller` writes the fabrication files from the board as it is.

### Fixed
- Firmware: the processor's independent watchdog now runs (0.5 s, reloaded once per control step). Before, a
  halt or a hang left the enables and set values as they were, with nothing watching the temperature. A reset
  brings everything up off, and the pull resistors hold the enables off meanwhile. The image of 0.2.0 and
  before does not have it. Never run on a board: bring-up step B15 is new.
- `check_supply.py` traced a current source's tap without regard to the copper layer: a track that passes under a
  surface pad on the other side counted as joined to it. On the board of 0.2.0 one source read 0.03 % low
  (`SOA` 0.50 %, is 0.53 %). Vias now join the layers, and a pad joins only what lies on its own side.
- `controller/relay.py` could lay two vias of one net on the same spot where two re-laid stretches met. The rule
  check reports that, and `touchup.py` then stops. Seen on the routing run named under Open; the committed
  board has no such via. Tried on that run's routing, rebuilt from the router's
  session file: the released script lays the two vias again, the corrected one lays one and leaves nothing
  unconnected. Not tried by a new routing run.

### Changed
- The fit check over the chip board (`controller/fit_check.py`) runs in every `./build.sh controller` and in the
  board job of the `check` workflow. Before, it ran only with a routing or export run, and never in the
  workflow.
- Current sources, sense side: tap and load leave the sense resistor's pad on tracks of their own on 10 of 11
  sources. The copper they shared added up to 0.65 % to the sense resistor and now adds nothing on those ten.
  `PHASEb`'s tap joins the load's track 12 mm from the pad instead of 25 mm: 0.07 %, was 0.13 %, and inside the
  limit of 0.1 % that holds for every source. Five load tracks were laid anew at 0.15 mm; the longest is 23 mm
  through 1 via. The tracks from sense resistor to chip come to 0.44 to 0.64 ohm of the 1.0 ohm allowed (were
  0.39 to 0.63).
- Current sources, rail side: 8 of 11 reference resistors have a track of their own to the sense resistor's pad.
  The rail between the two moved a source by up to 0.36 % of full scale with what the other sources drew, and
  now by 0.09 % at most. At three of the eight the rail ran through the resistor's pad and was led past it.
- Cooler: the 1.5 A path of `TEC_CS` no longer runs through the pad of the driver's `CS` pin and under the
  package. It is 0.80 mm wide and at 5 K (was 0.50 mm, 11 K), on 34 mm of new track through two vias of 0.40 mm
  drill, and the pin has a track of its own, with no pour over it, to the 50 mohm sense resistor's pad. Up to
  0.2.0 about 8 mohm of the path lay between the pin and the resistor, so the driver read the cooler's current
  about 16 % high (by the track lengths): a true 1.3 A would have read as 1.5 A, and the limit would have acted
  there. Now neither sense pin shares copper with the cooler's current. The narrow pours are 21.
- Converters: `TEC_LX1`, `TEC_LX2` and the 6.5 V converter's switch node read 0.80 mm and 5 K (were 0.50 to
  0.60 mm, 8 to 11 K). The check requires 0.8 mm on them and on `TEC_CS`. The 12 V input's single via is of
  0.6 mm drill, 4 K (was 0.4 mm, 8 K).
- `README.md` says who did the work: designed by an AI agent under the author's direction, who set the goals and the review gates.

### Open
- Three reference resistors (`SOA`, `DBRfb`, `DBRrb`) still hang on a rail that passes through their pad: an
  offset of 0.09, 0.06 and 0.02 % of full scale that moves with the other sources' currents, inside the 0.1 %
  the check allows. The script found no way to lead the rail past these three pads.
- The self-check of the sense-pin row places its faults itself. The earlier boards that had the fault were run
  by hand (see Added) and are in no test.
- The rule check holds the 0.15 mm gap between nets only. Inside a net the board has 180 closer places (156 on
  the board of 0.2.0). The supply check counts them as joined for the current sources and for the cooler's
  sense pins.
- The routing chain was run on a copy, first with the script as it was before the cooler's second sense pin
  and the rule against pours over a sense track. It stopped in `touchup.py` at the
  two vias on one spot (see Fixed). With one of them taken out by hand the touch-up ran through and the supply
  check stopped the board: both rails of the current sources came out of the router 0.15 and 0.20 mm wide where
  0.5 mm is asked, two new load tracks were 204 and 254 mm long (1.01 and 1.25 ohm of the 1.0 allowed), and four
  rails stayed at 0.12 to 0.36 %. All 11 taps passed and the rule check was at zero. A second run, with the
  script as it is now, stopped before the touch-up: the widening of supply tracks in `autoroute.py` did not
  settle on `V5` and `VQA`. The second sense pin's job has therefore laid no copper on this board yet: on the
  committed board `OS1` had its own track, and no new run got that far. A run is a different board every time;
  the limits are hard gates, so such a run is repeated, not shipped. The chain has not yet been shown to give a
  board that passes.
- `touchup.py` lays a load track of any length where a tap finds no other way; the check's 1.0 ohm is what stops
  one that is too long.
- The fit check lists every socket pin that the controller ties to ground and passes it; it does not ask which
  pins may be grounded. Today the list is the two absorber pins (TERM, TERMb), as the circuit intends. A signal
  pin grounded by mistake would be listed and would pass.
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
