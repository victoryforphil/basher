use serde::Deserialize;

#[derive(Clone, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Camera {
    pub horizontal_fov_deg: f32,
    pub tilt_deg: f32,
}

impl Default for Camera {
    fn default() -> Self {
        Self {
            horizontal_fov_deg: 90.0,
            tilt_deg: 0.0,
        }
    }
}

impl Camera {
    pub(crate) fn validate(&self) -> Result<(), &'static str> {
        if !(20.0..=150.0).contains(&self.horizontal_fov_deg)
            || !(-90.0..=90.0).contains(&self.tilt_deg)
        {
            return Err("camera FOV must be 20..150 degrees and tilt -90..90 degrees");
        }
        Ok(())
    }
}
