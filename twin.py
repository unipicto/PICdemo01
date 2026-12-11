"""Digital twin of the demonstrator: the firmware's own control logic in the loop with models of the board.

The firmware half is firmware/examples/twin.rs: the same Controller, settings (BOARD) and command replies
as the board's processor, stepped every 10 ms. This file is the hardware half: converters, current
sources, the cooler driver and cooler, the thermistor, the laser and its monitor photodiode, using
demo_params.py (P for the chip, TWIN for the board around it). The operating point it reaches goes
to link_sim.static_figures for the launch figures.

Scenario: set values, start, cool from ambient to 25 degC, lasers on, the thermistor comes loose at
25 s (fault), is reconnected, clear.

    python twin.py   ->  results/twin.png, results/twin.csv, results/twin.txt
"""
import csv
import os
import subprocess

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from demo_params import LIMITS, TWIN, nominal
from link_sim import dbm, static_figures

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results")
T = {k: v[0] for k, v in TWIN.items()}
DT = 0.010
STEPS = 3000
SCRIPT = {50: ["set GAIN 80", "set SOA 60", "set MZT1 -3"], 100: ["start", "status"], 2000: ["status"],
          2700: ["status"], 2800: ["clear", "status"]}
LOOSE = range(2500, 2700)                     # thermistor disconnected
LASER, SOA = "GAIN", "SOA"


def channels():
    with open(os.path.join(HERE, "controller", "channels.csv"), newline="") as f:
        return [r for r in csv.DictReader(f) if r["kind"] != "read"]


def ntc_code(temp_c, loose):
    """Thermistor node as the read-out converter's code: 2.5 V over 10 k fixed and the thermistor."""
    if loose:
        volts = 2.5
    else:
        r = T["ntc_r25"] * np.exp(T["ntc_beta"] * (1 / (temp_c + 273.15) - 1 / 298.15))
        volts = 2.5 * r / (r + 10e3)
    return int(np.clip(32768 + volts / 0.0003125, 0, 65535))


def tec_current(tec_on, tec_set):
    """Driver: CTLI = (V_set x 100k + 1.5 V x 10k) / 110k; I = (CTLI - 1.5 V) / (10 x 50 mohm), clamped."""
    if not tec_on:
        return 0.0
    ctli = (tec_set * 3.3 / 4095 * 100e3 + 1.5 * 10e3) / 110e3
    return float(np.clip((ctli - 1.5) / 0.5, -T["tec_limit"], T["tec_limit"]))


def heat_pumped(current, cold_c, hot_c):
    """Heat taken from the cold side (W); positive current cools."""
    cold_k = cold_c + 273.15
    return T["tec_seebeck"] * current * cold_k - 0.5 * current**2 * T["tec_resistance"] - T["tec_conductance"] * (hot_c - cold_c)


def laser_power(p, current, temp_c):
    threshold = p["laser_threshold"] * np.exp((temp_c - 25) / T["threshold_t0"])
    return p["laser_slope"] * max(current - threshold, 0.0), threshold


def main():
    chans = channels()
    exe = os.path.join(HERE, "firmware", "target", "release", "examples", "twin")
    subprocess.run(["cargo", "build", "--release", "--quiet", "--example", "twin"], cwd=os.path.join(HERE, "firmware"), check=True)
    fw = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

    def ask(line):
        fw.stdin.write(line + "\n")
        return fw.stdout.readline().split()

    p = nominal()
    temp = T["ambient"]
    log, replies = [], []
    for k in range(STEPS):
        for c in SCRIPT.get(k, []):
            replies.append((k * DT, c, " ".join(ask("cmd " + c)[1:])))
        out = ask("tick %d 12000" % ntc_code(temp, k in LOOSE))
        state, tec_on, en_vq, tec_set = out[1], out[2] == "1", out[3] == "1", int(out[4])
        codes = [int(x) for x in out[5:]]
        ma = {c["name"]: codes[int(c["converter_channel"])] / 65535 * 2.5 * float(c["per_volt"]) for c in chans}
        drive = {n: (v if en_vq else 0.0) for n, v in ma.items() if not n.startswith("MZT")}   # sources need their rail
        i_tec = tec_current(tec_on, tec_set)
        heat_in = sum(drive.values()) * 1e-3 * T["diode_voltage"]
        dtemp = (heat_in - heat_pumped(i_tec, temp, T["ambient"]) + T["leak"] * (T["ambient"] - temp)) / T["heat_capacity"]
        temp += dtemp * DT
        power, threshold = laser_power(p, drive[LASER] * 1e-3, temp)
        log.append(dict(t=k * DT, state=state, temp=temp, i_tec=i_tec, gain_ma=drive[LASER], soa_ma=drive[SOA],
                        bias_v=ma["MZT1"], power_mw=power * 1e3, mon_ua=power * T["mon_tap"] * p["pd_resp"] * 1e6,
                        wavelength_nm=p["wavelength"] * 1e9 + T["wavelength_drift"] * 1e9 * (temp - 25), rails=int(en_vq)))
    fw.stdin.close()
    fw.wait()

    # operating point just before the thermistor comes loose -> the link model
    op = log[LOOSE.start - 1]
    q = dict(p, laser_current=op["gain_ma"] * 1e-3, laser_threshold=laser_power(p, 0, op["temp"])[1])
    fig = static_figures(q)
    running = [r for r in log if r["state"] == "Running"]
    t_run = running[0]["t"] if running else float("nan")
    settled = [r for r in log if r["t"] > t_run + 5 and r["t"] < LOOSE.start * DT]
    off_after = next(r["t"] for r in log if r["t"] >= LOOSE.start * DT and r["gain_ma"] == 0 and not r["rails"]) - LOOSE.start * DT

    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "twin.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(log[0]))
        w.writeheader()
        w.writerows(log[::10])

    lines = ["# Digital twin run (twin.py)", "",
             "Firmware control logic (firmware/examples/twin.rs, board settings) in the loop with board and chip models",
             "(demo_params.py TWIN and P). Every board-level model value is assumed; see TWIN for each source.", "",
             "| time (s) | command | reply |", "|---|---|---|"]
    lines += ["| %.2f | `%s` | %s |" % r for r in replies]
    lines += ["", "| Result | Value |", "|---|---|",
              "| Ambient, start temperature | %.1f degC |" % T["ambient"],
              "| Running (lasers allowed) after | %.2f s |" % t_run,
              "| Temperature in the 5 s before the fault | %.3f to %.3f degC |" % (min(r["temp"] for r in settled), max(r["temp"] for r in settled)),
              "| Cooler current, steady | %.2f A (limit %.1f A) |" % (settled[-1]["i_tec"], T["tec_limit"]),
              "| GAIN, SOA currents | %.1f mA, %.1f mA |" % (op["gain_ma"], op["soa_ma"]),
              "| Laser power into the waveguide | %.2f mW |" % op["power_mw"],
              "| MON photodiode | %.1f uA |" % op["mon_ua"],
              "| Wavelength | %.2f nm (802.3 window 1530 to 1565 nm) |" % op["wavelength_nm"],
              "| Launch average power (link model) | %.2f dBm (limits %.1f to %.1f) |" % (fig["launch_avg"], LIMITS["launch_avg_min"][0], LIMITS["launch_avg_max"][0]),
              "| Launch OMA (link model) | %.2f dBm (limit %.1f) |" % (fig["launch_oma"], LIMITS["launch_oma_min"][0]),
              "| Extinction ratio (link model) | %.1f dB (limit %.1f) |" % (fig["er_db"], LIMITS["er_min"][0]),
              "| Thermistor loose to all currents off and rails off | %s |" % ("same 10 ms control step" if off_after < DT else "%.0f ms" % (off_after * 1e3))]
    with open(os.path.join(OUT, "twin.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    t = np.array([r["t"] for r in log])
    col = lambda key: np.array([r[key] for r in log])
    shade = {"Cooling": "#dbe9f6", "Running": "#dff0d8", "Off": "#eeeeee"}
    f, ax = plt.subplots(4, 1, figsize=(9, 10), sharex=True)
    for a in ax:
        for name, colour in shade.items():
            a.fill_between(t, 0, 1, where=[r["state"] == name for r in log], color=colour, transform=a.get_xaxis_transform(), lw=0)
        a.fill_between(t, 0, 1, where=[r["state"].startswith("Fault") for r in log], color="#f6d6d6", transform=a.get_xaxis_transform(), lw=0)
        a.grid(alpha=0.3)
    ax[0].plot(t, col("temp"), color="C3"); ax[0].axhline(25, color="grey", ls="--", lw=0.8)
    ax[0].set_ylabel("carrier (degC)"); ax[0].set_title("Digital twin: firmware control logic in the loop with board and chip models")
    ax[1].plot(t, col("i_tec"), color="C0"); ax[1].set_ylabel("cooler current (A)")
    ax[2].plot(t, col("gain_ma"), label="GAIN"); ax[2].plot(t, col("soa_ma"), label="SOA"); ax[2].plot(t, col("rails") * 5, color="k", lw=0.8, label="quiet rails on")
    ax[2].set_ylabel("current (mA)"); ax[2].legend(loc="upper right", fontsize=8)
    ax[3].plot(t, col("power_mw"), color="C2"); ax[3].set_ylabel("laser power (mW)"); ax[3].set_xlabel("time (s)")
    for x, y, label in ((1.0, 0.97, "start"), (25.0, 0.97, "thermistor loose"), (28.0, 0.80, "clear")):
        ax[0].text(x + 0.1, y, label, transform=ax[0].get_xaxis_transform(), fontsize=8, va="top")
    ax[3].text(0.01, 0.92, "grey off, blue cooling, green running, red fault", transform=ax[3].transAxes, fontsize=8)
    f.tight_layout()
    f.savefig(os.path.join(OUT, "twin.png"), dpi=130)
    print("\n".join(lines[-13:]))
    print("OK: results/twin.png, twin.csv, twin.txt")


if __name__ == "__main__":
    main()
