use glam::{Quat, Vec3};
use serde::Serialize;

#[derive(Clone, Copy, Serialize)]
pub struct State {
    pub position: Vec3,
    pub velocity: Vec3,
    pub attitude: Quat,
    pub body_rates: Vec3,
}

impl State {
    pub fn level(position: Vec3) -> Self {
        Self {
            position,
            velocity: Vec3::ZERO,
            attitude: Quat::IDENTITY,
            body_rates: Vec3::ZERO,
        }
    }
}
