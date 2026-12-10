use super::{Outcome, GOAL_RADIUS};
use crate::physics::{integrate, Motors};
use crate::{Scene, State};

pub struct Sim {
    scene: Scene,
    state: State,
    motors: Motors,
    limit: u32,
    ticks: u32,
    outcome: Option<Outcome>,
}

impl Sim {
    pub fn new(scene: Scene, limit: u32) -> Result<Self, &'static str> {
        scene.validate()?;
        if limit == 0 {
            return Err("tick limit must be positive");
        }
        Ok(Self {
            state: State::level(scene.spawn),
            motors: Motors::hovering(&scene.airframe),
            scene,
            limit,
            ticks: 0,
            outcome: None,
        })
    }

    pub fn state(&self) -> State {
        self.state
    }
    pub fn scene(&self) -> &Scene {
        &self.scene
    }
    pub fn ticks(&self) -> u32 {
        self.ticks
    }
    pub fn outcome(&self) -> Option<Outcome> {
        self.outcome
    }

    pub fn step(&mut self, action: [f32; 4], repeat: u32) -> Result<f32, &'static str> {
        if repeat == 0 || !action.iter().all(|a| (0.0..=1.0).contains(a)) {
            return Err("expected positive repeat and four motor thrust fractions in [0,1]");
        }
        if self.outcome.is_some() {
            return Err("episode finished; reset first");
        }
        let before = self.state.position.distance(self.scene.goal);
        for _ in 0..repeat {
            let thrust = self.motors.thrust(&self.scene.airframe, action);
            integrate(
                &mut self.state,
                &self.scene.airframe,
                thrust,
                self.scene.wind,
            );
            self.ticks += 1;
            self.outcome = self.check_outcome();
            if self.outcome.is_some() {
                break;
            }
        }
        let bonus = match self.outcome {
            Some(Outcome::Goal) => 10.0,
            Some(Outcome::Collision) => -10.0,
            _ => 0.0,
        };
        Ok(before - self.state.position.distance(self.scene.goal) + bonus)
    }

    fn check_outcome(&self) -> Option<Outcome> {
        if self.scene.contact(self.state.position) {
            return Some(Outcome::Collision);
        }
        if self.state.position.distance(self.scene.goal) <= GOAL_RADIUS {
            return Some(Outcome::Goal);
        }
        if self.ticks == self.limit {
            return Some(Outcome::Timeout);
        }
        None
    }
}
