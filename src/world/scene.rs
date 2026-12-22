use super::{Gust, Obstacle};
use glam::Vec3;
use serde::Deserialize;
const RADIUS: f32 = 0.15;

#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Scene {
    #[serde(default)]
    pub airframe: crate::Airframe,
    #[serde(default)]
    pub camera: crate::Camera,
    pub spawn: Vec3,
    #[serde(default)]
    pub spawn_rpy_deg: Vec3,
    pub goal: Vec3,
    #[serde(default)]
    pub wind: Vec3,
    pub gust: Option<Gust>,
    #[serde(default)]
    pub obstacles: Vec<Obstacle>,
}

impl Scene {
    pub fn wind_at(&self, time_s: f64) -> Vec3 {
        match &self.gust {
            Some(gust) => self.wind + gust.velocity(time_s),
            None => self.wind,
        }
    }

    pub(crate) fn contact(&self, p: Vec3) -> bool {
        p.z <= RADIUS
            || self
                .obstacles
                .iter()
                .any(|b| p.distance_squared(p.clamp(b.min, b.max)) <= RADIUS * RADIUS)
    }

    pub(crate) fn first_contact(&self, start: Vec3, end: Vec3) -> Option<f32> {
        let ground = (end.z <= RADIUS).then(|| (start.z - RADIUS) / (start.z - end.z));
        self.obstacles
            .iter()
            .filter_map(|b| b.sweep(start, end, RADIUS))
            .chain(ground)
            .min_by(f32::total_cmp)
    }

    pub(crate) fn validate(&self) -> Result<(), &'static str> {
        self.airframe.validate()?;
        self.camera.validate()?;
        if let Some(gust) = &self.gust {
            gust.validate()?;
        }
        if !self.spawn.is_finite() || !self.goal.is_finite() || !self.wind.is_finite() {
            return Err("scene coordinates must be finite");
        }
        if !self.spawn_rpy_deg.is_finite() {
            return Err("spawn roll, pitch and yaw must be finite");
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
