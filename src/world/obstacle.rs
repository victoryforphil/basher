use glam::Vec3;
use serde::Deserialize;

#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Obstacle {
    pub min: Vec3,
    pub max: Vec3,
}
