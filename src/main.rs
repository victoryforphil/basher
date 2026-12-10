use basher::{Scene, Sim};
use serde::Deserialize;
use serde_json::{json, Value};
use std::io::{self, BufRead, Write};

#[derive(Deserialize)]
#[serde(tag = "op", rename_all = "lowercase")]
enum Request {
    Reset { scene: Scene, limit: u32 },
    Step { action: [f32; 4], repeat: u32 },
    Render { width: usize, height: usize },
}

fn handle(sim: &mut Option<Sim>, line: &str) -> Result<(Value, Vec<u8>), String> {
    let request = serde_json::from_str(line).map_err(|e| e.to_string())?;
    if let Request::Reset { scene, limit } = request {
        let next = Sim::new(scene, limit)?;
        let reply = json!({"state": next.state(), "hover_fraction": next.scene().airframe.hover_fraction(), "dt": basher::DT});
        *sim = Some(next);
        return Ok((reply, vec![]));
    }
    let sim = sim.as_mut().ok_or("reset first")?;
    match request {
        Request::Step { action, repeat } => {
            let reward = sim.step(action, repeat)?;
            Ok((
                json!({"state": sim.state(), "ticks": sim.ticks(), "outcome": sim.outcome(), "reward": reward}),
                vec![],
            ))
        }
        Request::Render { width, height } => {
            let pixels = basher::render_rgb(sim.scene(), sim.state(), width, height)?;
            Ok((json!({"bytes": pixels.len()}), pixels))
        }
        Request::Reset { .. } => unreachable!(),
    }
}

fn main() -> io::Result<()> {
    let mut sim = None;
    let mut out = io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let (reply, bytes) =
            handle(&mut sim, &line?).unwrap_or_else(|e| (json!({"error": e}), vec![]));
        writeln!(out, "{reply}")?;
        out.write_all(&bytes)?;
        out.flush()?;
    }
    Ok(())
}
