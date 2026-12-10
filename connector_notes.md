# Onboard optical connector: material and concept data

Only the facts that bear on the onboard / co-packaged connector and its micro-lens
array. The figures come from one resin supplier's public datasheet, brochures and
press releases for a high-index, high-temperature polyetherimide-class thermoplastic.
Supplier and trade names are left out on purpose; "DS" below means that datasheet,
"PR" the supplier's press material.

## Connector concept

| Fact | Source |
|---|---|
| Expanded-beam coupling: a free-form lens array on each side of the connector interface turns the fibre-array modes into wider free-space beams. | PR |
| Purpose: bridge the size gap between small chip waveguide modes and larger single-mode fibre modes. | PR |
| Benefit: looser sideways alignment at the interface and less sensitivity to dust. | PR |
| The arrays are micro-moulded from the high-index thermoplastic and used with established fibre connector technology; a mountable lens array with MPO connector pins was shown. | PR |
| A variant with total internal reflection turns the beam 90 degrees, for VCSEL or photodiode to chip coupling in a standard MT ferrule connector. Not used here: this chip is edge-coupled. | PR |
| Target use: co-packaged optics, where the optics sit close to the switch ASIC. | PR |

## Lens material: high-index polyetherimide-class thermoplastic

| Property | Value | Source |
|---|---|---|
| Refractive index, Sellmeier (valid 0.5 to 1.7 um) | B = 0.56262, 0.56145, 0.56329; C = 0.03324, 0.03264, 0.03307 | DS |
| Refractive index, table (resin series) | 1.665 at 589 nm, 1.639 at 850 nm, 1.627 at 1310 nm | DS |
| External transmission at 1 mm, uncoated | 87 % at 850 nm, 88 % at 1310 nm | DS |
| Transmission with anti-reflection coating on both sides | over 95 % | DS |
| dn/dT (23 to 140 C, at 1270 nm) | -10 x 10^-5 per C | DS |
| Thermal expansion (-40 to 150 C) | 5 x 10^-5 per C | DS |
| Glass transition temperature | 280 C (Vicat 279 C, HDT 269 C) | PR, DS |
| Abbe number | 18 | DS |

**The two index figures disagree.** The Sellmeier constants give 1.649 at 1310 nm, the
table gives 1.627. The simulation uses the Sellmeier constants, because they are given
for the specific grade and the table for the whole series. 

## Assembly and reliability

| Fact | Source |
|---|---|
| Survives lead-free reflow soldering: 260 C peak (JEDEC), 245 to 260 C per J-STD-020A. | DS |
| The lens array can be aligned to fibre and chip with optically transparent adhesive before reflow. | PR |
| Adhesives: the supplier lists dual-cure translucent, transparent and opaque optical adhesives as tested on FR-4 and ceramics. | DS |
| Alternative to epoxy: nano-silver sintering paste to fix the array to the board . | PR |
| After three reflow passes: no blistering, signal loss at most 0.4 dB (5 parts). | DS |
| After 1000 h hydro ageing: no haze, signal loss at most 1 dB. | DS |
| Micro-moulding yields millimetre-size parts in volumes of millions, with no grinding or polishing. | PR |

## Not in the brief (assumed in `connector_sim.py`)

Port pitch, lens shape and thickness, mode sizes of chip and fibre, operating
wavelength, the gap between the two arrays, and the chip's own thermal expansion.
