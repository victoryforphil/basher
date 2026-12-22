use super::{Outcome, GOAL_RADIUS};
use crate::physics::{integrate, Motors};
use crate::{Scene, State};

pub struct Sim {
    scene: Scene,
    state: State,
    motors: Motors,
    wind: glam::Vec3,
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
        let angles = scene.spawn_rpy_deg;
        let attitude = glam::Quat::from_euler(
            glam::EulerRot::ZYX,
            angles.z.to_radians(),
            angles.y.to_radians(),
            angles.x.to_radians(),
        );
        Ok(Self {
            state: State {
                attitude,
                ..State::level(scene.spawn)
            },
            motors: Motors::hovering(&scene.airframe),
            wind: scene.wind_at(0.0),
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
    /// World wind used in the last physics tick, or initial wind before stepping.
    pub fn wind(&self) -> glam::Vec3 {
        self.wind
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
            let start = self.state.position;
            let thrust = self.motors.mean_thrust(action);
            self.wind = self
                .scene
                .wind_at(f64::from(self.ticks) * f64::from(crate::DT));
            integrate(&mut self.state, &self.scene.airframe, thrust, self.wind);
            self.ticks += 1;
            self.outcome = self.check_outcome(start);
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

    fn check_outcome(&mut self, start: glam::Vec3) -> Option<Outcome> {
        let end = self.state.position;
        let contact = self.scene.first_contact(start, end);
        let goal = crate::world::sweep::sphere_entry(
            start - self.scene.goal,
            end - start,
            GOAL_RADIUS,
            1.0,
        );
        let event = match (contact, goal) {
            (Some(hit), Some(arrived)) if arrived < hit => Some((arrived, Outcome::Goal)),
            (Some(hit), _) => Some((hit, Outcome::Collision)),
            (None, Some(arrived)) => Some((arrived, Outcome::Goal)),
            _ => None,
        };
        if let Some((fraction, outcome)) = event {
            self.state.position = start.lerp(end, fraction);
            return Some(outcome);
        }
        if self.ticks == self.limit {
            return Some(Outcome::Timeout);
        }
        None
    }
}
