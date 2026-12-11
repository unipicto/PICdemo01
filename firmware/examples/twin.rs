//! The firmware's control logic, stepped by a model of the board (`twin.py`): the firmware half of the digital twin.
//! It runs `Controller` with the board's own settings (`BOARD`), one line in, one line out:
//!   `cmd <text>`            -> `reply <text>`, as the serial ports answer
//!   `tick <ntc> <supply_mv>` -> `out <state> <tec_on> <en_vq> <tec_set> <16 set-point codes>`, after one 10 ms step
use picdemo01_control::{parse, Controller, Inputs, BOARD};
use std::io::{self, BufRead, Write};

fn main() {
    let mut c = Controller::new(BOARD);
    let mut spoke = false;
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        if let Some(text) = line.strip_prefix("cmd ") {
            let reply = match parse(text) {
                Some(cmd) => {
                    spoke = true;
                    c.reply(cmd)
                }
                None => "?",
            };
            writeln!(out, "reply {reply}").unwrap();
        } else if let Some(args) = line.strip_prefix("tick ") {
            let v: Vec<u16> = args.split_whitespace().map(|w| w.parse().unwrap()).collect();
            let o = *c.tick(&Inputs { ntc: v[0], supply_mv: v[1], host_spoke: spoke }, 10);
            spoke = false;
            let codes: Vec<String> = o.dac.iter().map(u16::to_string).collect();
            writeln!(out, "out {:?} {} {} {} {}", c.state(), o.tec_on as u8, o.en_vq as u8, o.tec_set, codes.join(" ")).unwrap();
        } else {
            panic!("unknown line {line:?}");
        }
        out.flush().unwrap();
    }
}
