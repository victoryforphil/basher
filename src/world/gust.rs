use glam::Vec3;
use serde::Deserialize;

#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Gust {
    pub amplitude: Vec3,
    pub period_s: f32,
}

impl Gust {
    pub(crate) fn validate(&self) -> Result<(), &'static str> {
        if !self.amplitude.is_finite() {
            return Err("gust amplitude must be finite");
        }
        if !self.period_s.is_finite() || self.period_s <= 2.0 * crate::DT {
            return Err("gust period must exceed two physics ticks");
        }
        Ok(())
    }

    pub(crate) fn velocity(&self, time_s: f64) -> Vec3 {
        let phase = std::f64::consts::TAU * time_s / f64::from(self.period_s);
        self.amplitude * phase.sin() as f32
    }
}
