use super::Obstacle;
use glam::Vec3;
use serde::Deserialize;

#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Scene {
    #[serde(default)]
    pub airframe: crate::Airframe,
    #[serde(default)]
    pub camera: crate::Camera,
    pub spawn: Vec3,
    pub goal: Vec3,
    #[serde(default)]
    pub wind: Vec3,
    #[serde(default)]
    pub obstacles: Vec<Obstacle>,
}

impl Scene {
    pub(crate) fn contact(&self, p: Vec3) -> bool {
        const RADIUS: f32 = 0.15;
        p.z <= RADIUS
            || self
                .obstacles
                .iter()
                .any(|b| p.distance_squared(p.clamp(b.min, b.max)) <= RADIUS * RADIUS)
    }

    pub(crate) fn validate(&self) -> Result<(), &'static str> {
        self.airframe.validate()?;
        self.camera.validate()?;
        if !self.spawn.is_finite() || !self.goal.is_finite() || !self.wind.is_finite() {
            return Err("scene coordinates must be finite");
        }
        if self
            .obstacles
            .iter()
            .any(|b| !b.min.is_finite() || !b.max.is_finite() || !b.min.cmplt(b.max).all())
        {
            return Err("obstacle max must exceed min on each axis");
        }
        if self.contact(self.spawn) || self.contact(self.goal) {
            return Err("spawn and goal must clear the ground and obstacles");
        }
        Ok(())
    }
}
