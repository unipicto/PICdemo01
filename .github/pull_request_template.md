## What this changes

<!-- One or two sentences. Link the issue if there is one. -->

## Checks

- [ ] I ran the stage I changed and committed its generated outputs with the script
- [ ] `cargo test --manifest-path firmware/Cargo.toml` passes (if firmware changed)
- [ ] `python link_sim.py` leaves no FAIL in `results/summary.md` (if a model changed)
- [ ] KiCad rule checks are at zero for any board I touched
- [ ] Every new device value has its source in `demo_params.py`
- [ ] `CHANGELOG.md` has a line under "Unreleased"; changed results say by how much and why
