"""Talk to the PICdemo01 controller from Python (commands: docs/user_guide.md).

    python tools/picdemo.py <port> status                        # any command, reply printed
    python tools/picdemo.py <port> li GAIN 0 120 5 [settle_s]    # sweep a current, log every reading -> li_GAIN.csv
    python tools/picdemo.py --selftest                           # checks the reply parser, no board needed

As a library:
    from picdemo import Board
    with Board("COM5") as b:
        b.cmd("set GAIN 80"); b.start(); print(b.read()["MON"])

Needs pyserial. Every sweep ends with `stop`, also on an error or Ctrl-C.
"""
import csv
import sys
import time


def parse_read(line):
    """'MON 1.000 mA, ..., ITEC 0.050 A' -> {'MON': 1.0, ..., 'ITEC': 0.05} (mA, V or A as the board sends)."""
    out = {}
    for item in line.split(","):
        name, value, _unit = item.split()
        out[name] = float(value)
    return out


class Board:
    def __init__(self, port, timeout=2.0, stop_on_exit=True, link=None):
        if link is None:
            import serial                            # only needed with a board
            link = serial.Serial(port, 115200, timeout=timeout)
            link.reset_input_buffer()
        self.s, self.stop_on_exit = link, stop_on_exit

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        try:
            if self.stop_on_exit:
                self.cmd("stop")                     # never leave a laser running
        finally:
            self.s.close()

    def cmd(self, line):
        self.s.write((line + "\n").encode())
        reply = self.s.readline().decode(errors="replace").strip()
        if not reply:
            raise TimeoutError("no reply to %r" % line)
        if reply == "?" or reply.startswith("refused"):
            raise ValueError("%r: %s" % (line, reply))
        return reply

    def status(self):
        return self.cmd("status")

    def read(self):
        return parse_read(self.cmd("read"))

    def start(self, timeout=120.0):
        """Start and wait until the cooler has settled and the currents run."""
        self.cmd("start")
        end = time.time() + timeout
        while (st := self.status()) != "Running":
            if st.startswith("Fault") or st == "Off" or time.time() > end:
                raise RuntimeError("not running: " + st)
            time.sleep(0.5)


def li(board, channel, lo, hi, step, settle=0.5, path=None):
    """Steps one current, records all readings at each step; returns the rows and writes a CSV."""
    rows, n = [], int(round((hi - lo) / step))
    board.cmd("set %s %g" % (channel, lo))
    board.start()
    for k in range(n + 1):
        value = lo + k * step
        board.cmd("set %s %g" % (channel, value))
        time.sleep(settle + abs(step) / 150)         # the board ramps at about full scale per second
        st = board.status()
        if st != "Running":
            raise RuntimeError("stopped at %s = %g: %s" % (channel, value, st))
        rows.append(dict({channel: value}, **board.read()))
        print("%s %7.2f  MON %.3f mA  ITEC %.3f A" % (channel, value, rows[-1]["MON"], rows[-1]["ITEC"]))
    board.cmd("set %s 0" % channel)
    with open(path or "li_%s.csv" % channel, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    return rows


class FakeLink:
    """Stands in for the serial port in the self-test: answers like the firmware, MON = 0.01 mA per mA above 10 mA."""
    def __init__(self):
        self.state, self.gain, self.sent, self.reply = "Off", 0.0, [], b""

    def write(self, data):
        line = data.decode().strip(); self.sent.append(line)
        w = line.split()
        if w[0] == "start": self.state, r = "Running", "ok"
        elif w[0] == "stop": self.state, r = "Off", "ok"
        elif w[0] == "status": r = self.state
        elif w[0] == "set" and w[1] == "GAIN": self.gain, r = float(w[2]), "ok"
        elif w[0] == "read":
            mon = 0.01 * max(self.gain - 10, 0) if self.state == "Running" else 0
            r = "MON %.3f mA, MONb 0.000 mA, PD2 0.000 mA, PD3 0.000 mA, PD4 0.000 mA, NTC 1.250 V, MZT2 0.000 V, MZT2b 0.000 V, ITEC 0.100 A" % mon
        else: r = "?"
        self.reply = (r + "\r\n").encode()

    def readline(self):
        return self.reply

    def close(self):
        pass


def selftest():
    r = parse_read("MON 1.000 mA, MONb 0.000 mA, PD2 0.000 mA, PD3 0.000 mA, PD4 0.000 mA, NTC 1.250 V, "
                   "MZT2 -4.000 V, MZT2b -4.000 V, ITEC 0.050 A")
    assert r == {"MON": 1.0, "MONb": 0.0, "PD2": 0.0, "PD3": 0.0, "PD4": 0.0, "NTC": 1.25, "MZT2": -4.0, "MZT2b": -4.0, "ITEC": 0.05}, r
    import os, tempfile
    link = FakeLink()
    with Board(None, link=link) as b:
        rows = li(b, "GAIN", 0, 40, 10, settle=0, path=os.path.join(tempfile.mkdtemp(), "li.csv"))
    assert [r["GAIN"] for r in rows] == [0, 10, 20, 30, 40] and abs(rows[-1]["MON"] - 0.3) < 1e-9, rows
    assert link.sent[-2:] == ["set GAIN 0", "stop"] and link.state == "Off", link.sent      # ends at zero, stopped
    try:
        Board(None, link=link).cmd("reboot")
    except ValueError:
        pass
    else:
        raise AssertionError("'?' must raise")
    print("OK: reply parser, sweep against a fake board, stop at the end")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--selftest"]:
        selftest()
    elif len(a) >= 5 and a[1] == "li":
        with Board(a[0]) as b:
            li(b, a[2], float(a[3]), float(a[4]), float(a[5]) if len(a) > 5 else 5.0, float(a[6]) if len(a) > 6 else 0.5)
    elif len(a) >= 2:
        with Board(a[0], stop_on_exit=False) as b:     # a single command, e.g. start, must stay in effect
            print(b.cmd(" ".join(a[1:])))
    else:
        sys.exit(__doc__)
