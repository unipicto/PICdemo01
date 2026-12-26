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
- From memory, to check at bring-up: the watchdog keeps counting while a debugger holds the processor, unless the
  debug tool freezes it. A stop of more than 0.5 s can then end in a reset.
- The controller's own USB port is a serial port only. Its boot pin is tied low: it cannot be flashed
  through that port.

## Files

| File | What |
|---|---|
| `circuit.py` | the circuit as data: every part, pin and net |
| `kisym.py`, `make_schematic.py` | writes the 22-page KiCad schematic and asserts that KiCad's netlist equals `circuit.py` |
| `make_board.py` | places every part and writes the rules: outline keep-outs, track widths per net |
| `autoroute.py` | routes with Freerouting, imports the result, widens supply tracks, checks widths and plane connections |
| `relay.py`, `touchup.py`, `check_supply.py` | re-lays and pours the thin stretches of the high-current nets; gives each current source's feedback tap and reference resistor, and the cooler driver's two sense pins, a track of its own to the sense resistor, leads a net past such a pad where it passes through it, widens supply tracks and vias in place; measures the copper from each source to each load of every net in a supply class, estimates its temperature rise and that of the vias in the path, and judges the current sources' tracks by resistance, their taps and rails by the copper they share with a load, and the cooler driver's two sense pins by what else their copper meets |
| `controller.kicad_sch`, `sheets/`, `drawings/schematic.pdf`, `erc.rpt` | schematic, 0 electrical rule violations |
| `controller.kicad_pcb`, `drc.rpt` | the routed board and KiCad's rule check report |
| `drawings/placement.pdf`, `drawings/render_top.png`, `drawings/render_bottom.png` | placement drawing and renders |
| `fit_check.py` | checks the sockets, screw holes and clear area against the chip board, in every controller build |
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
- Last comes `touchup.py`, for what the router cannot know. A current source is as exact as the voltage across
  its sense resistor, and the router joins a net wherever that is shortest. The script gives the feedback tap of
  each of the 11 sources, and its reference resistor on the rail side, a track of its own to the sense resistor's
  pad and cuts the old branch. A tap that finds no way to the pad may join the load's track close to the pad,
  where that adds 0.05 % at most; failing that the load's track is laid anew, and failing that the tap joins the
  load's track as close to the pad as it gets. Where the rail passes through a reference resistor's pad on its
  way to other parts, a track to the sense resistor alone changes nothing: the rail is first led past the pad,
  as wide as it was, and the pad then hangs on its own track only. The cooler driver's two sense pins, `CS` on
  `TEC_CS` and `OS1` on `TEC+`, are treated the same way, and no pour is laid over a pin's own track. Nothing is
  cut unless a way is found, and if the rule check objects to what one of these
  jobs laid, the step is done again without that job. The script then widens the cooler's switch and sense nets
  and the 6.5 V converter's switch node to 0.8 mm in place as far as the rule check allows, lays a narrow pour
  beside what is still thinner, and drills the 12 V input's single via 0.6 mm and the cooler path's new vias
  0.4 mm. On the committed board, sense side: 5 sources by a new tap track to the pad, `PHASEb` by a tap that
  joins the load's track 12 mm from the pad, 5 by a new load track of 0.15 mm (the longest, `SOAb`'s, is 23 mm
  through 1 via). Rail side: 8 of 11 reference resistors, 3 of them with the rail led past the pad on 4 to 23 mm
  of new 0.5 mm track through vias of 0.25 mm drill (1 K at the rail's 0.42 A). Cooler: 34 mm of new 0.8 mm
  track past the `CS` pin; `OS1` had a track of its own already. Further 21 mm of track widened to 0.8 mm and
  11 mm to 0.6 mm, 21 narrow pours, none over a sense pin's track.
  Inside a net the rule check sees no gap, and the board has such gaps: 180 places where tracks or vias of one
  net on the outer layers lie closer than 0.15 mm without touching, down to a few µm (156 on the board of
  0.2.0), left by the router and by these scripts alike. In the current sources' nets most
  lie between pieces of one and the same track, or at a pad. A fabricator may close them. `check_supply.py`
  therefore takes copper of one net that is closer than the gap rule as joined, at the point that hurts most:
  the tap's track against the load's, the reference's track and pad against the rest of the rail, a cooler
  sense pin's copper against the rest of its net. The figures below are read that way. With that distance at
  0.3 mm instead, several sources would fail: the margin is the gap rule, not more.
  The committed board is the routing run of 0.1.0 with this script applied to it, not a new run. A new run ends
  with the script (`autoroute.py`). One such run was made on a copy. It
  stopped in `touchup.py`, at two vias that `relay.py` had laid on one spot (since corrected). With one of them
  taken out by hand the touch-up ran through, and the supply check stopped the board. The router had left the
  two rails of the current sources 0.15 and 0.20 mm wide where 0.5 mm is asked, and `relay.py` found no wide way
  for them. `touchup.py` brought all 11 taps to nothing shared and gave the cooler's sense pin its track, but two
  of its new load tracks came out 204 and 254 mm long, 1.01 and 1.25 Ω against the 1.0 Ω allowed, and only 4 of
  11 reference resistors got their track: four rails stayed at 0.12 to 0.36 %. A second run, with
  the script as it is now, stopped earlier: the widening of supply tracks in `autoroute.py` did not settle on
  `V5` and `VQA`, so re-lay and touch-up did not run. Every run is a different board; such a run is thrown away
  and the routing repeated. The chain has not yet been shown to give a board
  that passes.
- The router sometimes squeezes a signal track below the minimum width through a gap that is too small
  (seen in two of four runs). `autoroute.py` brings such pieces (under 1 mm long) up to the minimum;
  KiCad's rule check then fails on clearance, and the answer is another run.
- Runs took 95 minutes before the cooler driver's pins were laid by rule and 2 to 3 minutes after. Why
  is not established: the analogue 5 V and -3.3 V rails left the wide class at the same time.
- A supply-first run (supply nets routed alone, locked, then the rest) was tried and came out worse.

**Supply paths, measured** by `check_supply.py`: each net's copper (tracks, pads, vias, pours) is drawn
on a 0.05 mm grid and the widest track that fits all the way from source to load is found. The last
1.5 mm at a pin is not judged, or less where source and load are closer than 3 mm, so that the copper between two
near pads is always judged (`TEC_LX1`: pads 2 mm apart). Required: 0.8 mm on the 12 V input, on the cooler's switch
nets (`TEC_LX1`, `TEC_LX2`) and on the 6.5 V converter's switch node; 0.5 mm on the cooler's sense net and leads,
the 5 V converter's switch node, the 5 V feed to the cooler driver, the feed to the current sources' regulators and
their rails. A path with a current that is not joined at all fails. An inner pour of the net counts as a joint between
the vias that touch it and is not itself measured.

A reading is not rounded up: it can be one 0.05 mm step under the copper, never over. Up to 0.1.1 this table gave
`TEC_LX1` and `TEC_LX2` as 0.80 mm: the copper between their near pads was not judged, and readings were rounded up
by one step. They were 0.50 mm and 0.60 mm and passed the 0.5 mm then required. Since 0.3.0 the copper itself is
wider: both read 0.80 mm and 5 K, and 0.8 mm is required.

**What must be judged comes from the design.** Every net the board's project file puts in a supply class, 15 on
this board, needs a row in the script or a stated reason, or the check fails. It also fails on a class that names
no net and on a project file that names no supply class. Up to 0.1.1 the rows were a list kept by hand: `VQB`, `VQC`
and `VNEG` were never measured, and `VQA` was measured to the amplifiers' supply pins, not to the sense resistors
that carry its current. The 11 current sources are in no class: the script finds them on the board by their sense
nets and judges them as well. It finds the cooler driver's two sense pins too, as the IC pins on either net of a
resistor whose value is given in milliohms. `check_supply.py controller --drop VNEG` must fail, and the workflow
runs it. The check runs in every `./build.sh controller` and in the `check` workflow; up to 0.1.1 it ran only after
a routing run.

The script holds a worst-case current for every judged path
and from it estimates two temperature rises (IPC-2221, outer layer): of the track at the measured width,
and of every via the whole current must pass, judged on its barrel. It fails above 20 K. Assumed, because
this board's fabrication files state neither: 35 µm copper and 18 µm hole plating. The currents are
the cooler driver's 1.5 A limit, each rail's sources at full scale (0.42 A and 0.15 A) and estimates, not
measurements. A path to one pin of several is judged at the whole current. Vias that share a current are not judged.

| Net | From | To | Copper at least this wide all the way, mm | Worst-case current, A | Rise at that width, K | Vias that carry all of it |
|---|---|---|---|---|---|---|
| V5 | L1.2 | U33.9 | 0.50 | 1.00 | 4 | 3 x 0.40 mm drill, 3 K |
| V5 | L1.2 | U33.11 | 0.50 | 1.00 | 4 | 3 x 0.40 mm drill, 3 K |
| V5 | L1.2 | U33.18 | 0.50 | 1.00 | 4 | 3 x 0.40 mm drill, 3 K |
| V5 | L1.2 | U33.20 | 0.50 | 1.00 | 4 | 3 x 0.40 mm drill, 3 K |
| V5 | L1.2 | U33.1 | 0.50 | 1.00 | 4 | 4 x 0.40 mm drill, 3 K |
| TEC_LX1 | L3.1 | U33.19 | 0.80 | 1.50 | 5 | none |
| TEC_LX1 | L3.1 | U33.21 | 0.80 | 1.50 | 5 | none |
| TEC_LX1 | L3.1 | U33.23 | 0.80 | 1.50 | 5 | none |
| TEC_LX2 | L4.1 | U33.6 | 0.80 | 1.50 | 5 | none |
| TEC_LX2 | L4.1 | U33.8 | 0.80 | 1.50 | 5 | none |
| TEC_LX2 | L4.1 | U33.10 | 0.80 | 1.50 | 5 | none |
| TEC_CS | L3.2 | R168.1 | 0.80 | 1.50 | 5 | 1 x 0.40 mm drill, 7 K |
| TEC+ | R168.2 | J6.1 | 0.80 | 1.50 | 5 | 1 x 0.40 mm drill, 7 K |
| TEC+ | R168.2 | J6.2 | 0.80 | 1.50 | 5 | 1 x 0.40 mm drill, 7 K |
| TEC- | L4.2 | J6.3 | 0.80 | 1.50 | 5 | 1 x 0.40 mm drill, 7 K |
| TEC- | L4.2 | J6.4 | 0.80 | 1.50 | 5 | 1 x 0.40 mm drill, 7 K |
| VIN_RAW | J1.1 | D1.2 | 0.80 | 1.60 | 6 | 1 x 0.60 mm drill, 4 K |
| V5_SW | U1.2 | L1.1 | 0.50 | 1.00 | 4 | none |
| V6_SW | U2.2 | L2.1 | 0.80 | 1.50 | 5 | none |
| +12V | D1.1 | U1.3 | 0.80 | 1.50 | 5 | none |
| +12V | D1.1 | U2.3 | 0.80 | 1.50 | 5 | none |
| +12V | D1.1 | U8.8 | 0.80 | - | - | - |
| +12V | D1.1 | U31.4 | 0.80 | - | - | - |
| +12V | D1.1 | U32.4 | 0.80 | - | - | - |
| V6 | L2.2 | U3.1 | 0.50 | 1.00 | 4 | 4 x 0.40 mm drill, 3 K |
| V6 | L2.2 | U4.1 | 0.50 | 1.00 | 4 | 4 x 0.40 mm drill, 3 K |
| V6 | L2.2 | U5.1 | 0.50 | 1.00 | 4 | 4 x 0.40 mm drill, 3 K |
| VNEG | U8.5 | U31.11 | 0.50 | 0.05 | 0 | 2 x 0.40 mm drill, 0 K |
| VNEG | U8.5 | U32.11 | 0.50 | 0.05 | 0 | 1 x 0.25 mm drill, 0 K, 1 x 0.40 mm drill, 0 K |
| I_GAIN_S2 | R58.2 | Q2.2 | 0.15 | 0.15 | 0 | 2 x 0.25 mm drill, 0 K |
| GAIN | Q2.3 | J7.4 | 0.15 | 0.15 | 0 | 3 x 0.25 mm drill, 0 K |
| I_SOA_S2 | R67.2 | Q4.2 | 0.15 | 0.15 | 0 | 2 x 0.25 mm drill, 0 K |
| SOA | Q4.3 | J7.2 | 0.15 | 0.15 | 0 | 2 x 0.25 mm drill, 0 K |
| I_DBRf_S2 | R76.2 | Q6.2 | 0.15 | 0.05 | 0 | 2 x 0.25 mm drill, 0 K |
| DBRf | Q6.3 | J7.3 | 0.15 | 0.05 | 0 | 2 x 0.25 mm drill, 0 K |
| I_DBRr_S2 | R85.2 | Q8.2 | 0.15 | 0.05 | 0 | 2 x 0.25 mm drill, 0 K |
| DBRr | Q8.3 | J7.6 | 0.15 | 0.05 | 0 | 4 x 0.25 mm drill, 0 K |
| I_PHASE_S2 | R94.2 | Q10.2 | 0.15 | 0.02 | 0 | 1 x 0.25 mm drill, 0 K |
| PHASE | Q10.3 | J7.5 | 0.15 | 0.02 | 0 | 1 x 0.25 mm drill, 0 K |
| I_GAINb_S2 | R103.2 | Q12.2 | 0.15 | 0.15 | 0 | 2 x 0.25 mm drill, 0 K |
| GAINb | Q12.3 | J9.4 | 0.15 | 0.15 | 0 | 1 x 0.25 mm drill, 0 K |
| I_SOAb_S2 | R112.2 | Q14.2 | 0.15 | 0.15 | 0 | 2 x 0.25 mm drill, 0 K |
| SOAb | Q14.3 | J9.2 | 0.15 | 0.15 | 0 | 2 x 0.25 mm drill, 0 K |
| I_DBRfb_S2 | R121.2 | Q16.2 | 0.15 | 0.05 | 0 | 2 x 0.25 mm drill, 0 K |
| DBRfb | Q16.3 | J9.3 | 0.15 | 0.05 | 0 | 2 x 0.25 mm drill, 0 K |
| I_DBRrb_S2 | R130.2 | Q18.2 | 0.15 | 0.05 | 0 | none |
| DBRrb | Q18.3 | J9.6 | 0.15 | 0.05 | 0 | 4 x 0.25 mm drill, 0 K |
| I_PHASEb_S2 | R139.2 | Q20.2 | 0.15 | 0.02 | 0 | 2 x 0.25 mm drill, 0 K |
| PHASEb | Q20.3 | J9.5 | 0.15 | 0.02 | 0 | 2 x 0.25 mm drill, 0 K |
| I_RSOA_S2 | R148.2 | Q22.2 | 0.15 | 0.15 | 0 | 2 x 0.25 mm drill, 0 K |
| RSOA | Q22.3 | J8.4 | 0.15 | 0.15 | 0 | 2 x 0.25 mm drill, 0 K |
| VQA | U3.10 | R58.1 | 0.50 | 0.42 | 1 | 4 x 0.40 mm drill, 0 K |
| VQA | U3.10 | R67.1 | 0.50 | 0.42 | 1 | 1 x 0.25 mm drill, 1 K, 4 x 0.40 mm drill, 0 K |
| VQA | U3.10 | R76.1 | 0.50 | 0.42 | 1 | 1 x 0.25 mm drill, 1 K, 4 x 0.40 mm drill, 0 K |
| VQA | U3.10 | R85.1 | 0.50 | 0.42 | 1 | 3 x 0.25 mm drill, 1 K, 4 x 0.40 mm drill, 0 K |
| VQA | U3.10 | R94.1 | 0.50 | 0.42 | 1 | 2 x 0.40 mm drill, 0 K |
| VQB | U4.10 | R103.1 | 0.50 | 0.42 | 1 | 2 x 0.40 mm drill, 0 K |
| VQB | U4.10 | R112.1 | 0.50 | 0.42 | 1 | 4 x 0.40 mm drill, 0 K |
| VQB | U4.10 | R121.1 | 0.50 | 0.42 | 1 | 1 x 0.25 mm drill, 1 K, 4 x 0.40 mm drill, 0 K |
| VQB | U4.10 | R130.1 | 0.50 | 0.42 | 1 | 1 x 0.25 mm drill, 1 K, 4 x 0.40 mm drill, 0 K |
| VQB | U4.10 | R139.1 | 0.50 | 0.42 | 1 | 1 x 0.25 mm drill, 1 K, 4 x 0.40 mm drill, 0 K |
| VQC | U5.10 | R148.1 | 0.50 | 0.15 | 0 | 2 x 0.40 mm drill, 0 K |

**Current sources.** At up to 151 mA heat does not limit their 0.15 mm tracks (under 1 K). Two other things do:

- Resistance. From the sense resistor through the transistor and the socket to the chip board's bond finger the
  tracks come to 0.44 to 0.64 Ω, at most 88 mV at full scale (every track of the three nets counted in series,
  which is more than the path; vias left out). The check fails above 1.0 Ω, and `spice_check.py` reaches full scale
  with that 1.0 Ω in series.
- Accuracy. The amplifier makes two points equal in voltage: the reference resistor's pad on the rail and the
  feedback tap. Copper that lies between one of them and the sense resistor's own pad, and carries load current,
  is an error.
  - Sense side. Up to 0.2.0 the feedback was tapped 7 to 25 mm along the track that carries the load current, so
    that copper added to the sense resistor: the set current was low by up to 0.65 % (`GAINb`). Tap and load now
    leave the sense resistor's pad on tracks of their own on 10 of 11 sources: nothing shared. `PHASEb`'s sense
    pad has one way out, a via in the pad; its tap now joins the load's track 12 mm from the pad instead of
    25 mm: 0.07 %, 14 µA at its 20 mA full scale (was 0.13 %; the table counts 12.6 mm, since just past the
    joint the two tracks are closer than the gap rule). The check fails above 0.1 %, the sense resistors'
    tolerance, and where a tap cannot be traced. No source has a limit of its own.
  - Rail side. The reference resistor hung on the rail some way from the sense resistor, and the rail between
    the two carries the other sources' current. The last column is that voltage with every source of the rail at
    full scale, in % of the source's own full scale: an offset that moves with what the others draw, so it cannot
    be calibrated out. Up to 0.2.0 it was up to 0.36 % (`PHASE`). Eight reference resistors now have a track of
    their own to the sense resistor's pad and read 0.00 %; at three of them the rail ran through the resistor's
    pad and was led past it first. **Open on three:** at `SOA`, `DBRfb` and `DBRrb` the rail runs through the
    pad as well and the script found no way to lead it past: 0.09, 0.06 and 0.02 %. The check holds this to
    0.1 % as well, either way.

  Estimated along track centre lines, vias left out. Bring-up step B10 allows ±2 %. Up to 0.2.0 the check traced
  the tap without regard to the copper layer, and `SOA` read 0.50 % where it was 0.53 %.

| Source | Full scale, mA | Sense resistor, ohm | Tracks from there to the chip, ohm (at most 1) | Drop in them at full scale, mV | Load-carrying track inside the sense loop, mm | It adds to the sense resistor, % (at most 0.1) | Rail between reference and sense resistor, % of full scale (at most 0.1 either way) |
|---|---|---|---|---|---|---|---|
| GAIN | 151 | 8.25 | 0.46 | 70 | 0.0 | 0.00 | +0.00 |
| SOA | 151 | 8.25 | 0.46 | 69 | 0.0 | 0.00 | +0.09 |
| DBRf | 50 | 24.9 | 0.44 | 22 | 0.0 | 0.00 | +0.00 |
| DBRr | 50 | 24.9 | 0.57 | 29 | 0.0 | 0.00 | +0.00 |
| PHASE | 20 | 61.9 | 0.60 | 12 | 0.0 | 0.00 | +0.00 |
| GAINb | 151 | 8.25 | 0.58 | 88 | 0.0 | 0.00 | +0.00 |
| SOAb | 151 | 8.25 | 0.45 | 68 | 0.0 | 0.00 | +0.00 |
| DBRfb | 50 | 24.9 | 0.46 | 23 | 0.0 | 0.00 | +0.06 |
| DBRrb | 50 | 24.9 | 0.53 | 26 | 0.0 | 0.00 | +0.02 |
| PHASEb | 20 | 61.9 | 0.64 | 13 | 12.6 | 0.07 | +0.00 |
| RSOA | 151 | 8.25 | 0.49 | 74 | 0.0 | 0.00 | +0.00 |

| Sense pin | Net | Sense resistor's pad | Track on the pin's side of that pad, mm | What else that copper meets (nothing allowed closer than 0.15 mm) |
|---|---|---|---|---|
| U33.16 | TEC_CS | R168.1 | 7.3 | nothing |
| U33.15 | TEC+ | R168.2 | 7.1 | nothing |
Self-check of that row: on 2 of 2 pins a track to another pad, a loose stub and a pour, put on the pin's copper in memory, were each found
OK supply paths: controller, 15 nets in a supply class, 11 current sources, 2 sense pins

- Width is not the whole story. The 5 V feed to the cooler driver is 0.5 mm wide over a long path (not
  measured on this board; it was 130 to 155 mm on earlier runs). At 130 mm of 35 µm copper that is about
  0.13 Ω, so about 0.13 V lost at the roughly 1 A the driver draws at full output (estimate: 1.5 A into
  the cooler at up to 3 V, from 5 V).
- Each cooler supply pin reaches the bottom track through one via, 0.25 mm drill, about 0.2 A per pin.
  These vias lie in the last 1.5 mm at a pin, so the check does not judge them.
- `TEC_CS` was the warmest stretch up to 0.2.0: 0.50 mm, 11 K at 1.5 A by the estimate. Its path ran through the
  pad of the driver's `CS` pin and on between the pin row and the thermal pad, where nothing can be widened.
  `touchup.py` led the net past the pin on 34 mm of new 0.8 mm track through two vias of 0.40 mm drill: 0.80 mm
  and 5 K now. The pin keeps a track of its own to the sense resistor's pad.
- That also took out an error nobody had looked for. The driver reads the cooler's current across the 50 mΩ
  resistor, between its pins `CS` and `OS1`. Up to 0.2.0, 8 mm of the old path, about 8 mΩ, lay between the `CS`
  pin and the resistor's pad and carried the cooler's current: about 16 % on top of the resistor by the track
  lengths, pads counted to their centres (the net had no pour then, and no via in that stretch). The cooler's
  current, its limit and its reading were scaled by that: a true 1.3 A would have read as 1.5 A, and the limit
  would have acted there; the temperature loop would still have settled. Now the pin has a track of its own,
  0.15 mm wide, to the resistor's pad, and no pour over it. A pour joins such a track to the current's path
  again: with the pours that `touchup.py` first laid over it, as over any thin stretch of that net, the pin met
  the path at the via where the current comes up, 0.75 mm before the pad's edge and 1.3 mm before the end of
  that track inside the pad: 0.5 to 0.8 mΩ, 1 to 2 % on a resistor of 1 % tolerance. Without them the pin shares
  nothing with the cooler's current, and outside the resistor's pad no other copper of the net lies within
  0.15 mm of its track. `OS1` had a track of its own already, into the resistor's other pad, and reads the same.
  `check_supply.py` judges both pins (third table): with the resistor's pad taken away, a pin's copper must hold
  no other pad, and no other copper of its net, pours included, may lie within 0.15 mm of it; a pin with no track
  to the pad fails too. Run on the board of 0.2.0 it fails on `CS`, whose track the inductor's and a capacitor's
  pad hang on; run on the board with those first pours it fails on the pour and on nothing else. Those
  runs were by hand. In every run the script also tries the row itself: on each pin that passes it puts a track
  to another pad of the net, a loose stub 0.1 mm beside the pin's track and a pour over it on the board in
  memory, one at a time, and stops unless each is found. The figures above are from a script that is not in
  the repository. `TEC_LX1`, `TEC_LX2` and the 6.5 V converter's switch node were at 8 to 11 K up to 0.2.0 and
  are at 5 K.
- The cooler's 1.5 A passes single vias on `TEC_CS`, `TEC+` and `TEC-`, 7 K each by the estimate. One open via
  opens the path.
- The whole 12 V input passes one via, of 0.6 mm drill since 0.3.0: 4 K at the 1.6 A estimated for this board (0.4 mm
  and 8 K up to 0.2.0). At the 3 A the supply may deliver it would be about 18 K. A second via beside it needs a new
  routing run.
- The analogue 5 V and -3.3 V rails are ordinary 0.15 mm tracks: their load was estimated at tens of mA,
  not read from the data sheets.

**Fit over the chip board** (`fit_check.py`, plan view only): 29 socket pins sit on 5 headers pin for
pin with matching signals, two screw holes line up, and no chip-board part lies under the controller
except the mating headers. The controller leaves three header pins open (R1, R2, TPD) and ties the two
absorber pins (TERM, TERMb) to ground, both as the circuit intends. Heights are not checked. The check runs in
every `./build.sh controller` and in the `check` workflow; up to 0.2.0 it ran only with a routing run.
A socket pin tied to ground passes only if `circuit.py` names it as an absorber pin (`ABSORBERS`).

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
The processor's independent watchdog is started before anything else, with a limit of 0.5 s, and reloaded at the
end of every control step and nowhere else. A halt or a hang in any part of the program therefore resets the
chip: the pull resistors hold the enables off meanwhile, and it comes up `Off` with the set values gone.
Built: `firmware/picdemo01-controller.hex`, 56 kB (57 408 bytes) of the 128 kB flash. Never run on a board.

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
