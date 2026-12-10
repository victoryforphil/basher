use glam::Vec3;
use serde::Deserialize;

#[derive(Clone, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Airframe {
    pub mass_kg: f32,
    pub motor_thrust_n: f32,
    pub rotor_lag_s: f32,
    pub inertia: Vec3,
    pub drag: Vec3,
}

impl Default for Airframe {
    fn default() -> Self {
        Self {
            mass_kg: super::MASS,
            motor_thrust_n: super::MAX_THRUST,
            rotor_lag_s: 0.025,
            inertia: Vec3::new(0.007, 0.007, 0.012),
            drag: Vec3::new(0.025, 0.04, 0.065),
        }
    }
}

impl Airframe {
    pub fn hover_fraction(&self) -> f32 {
        self.mass_kg * 9.81 / (4.0 * self.motor_thrust_n)
    }

    pub(crate) fn validate(&self) -> Result<(), &'static str> {
        if !(0.1..=5.0).contains(&self.mass_kg)
            || !(0.5..=50.0).contains(&self.motor_thrust_n)
            || !(0.001..=1.0).contains(&self.rotor_lag_s)
            || !self.inertia.cmpge(Vec3::splat(0.001)).all()
            || !self.inertia.cmple(Vec3::ONE).all()
            || !self.drag.cmpge(Vec3::ZERO).all()
            || !self.drag.cmple(Vec3::ONE).all()
            || self.hover_fraction() >= 1.0
        {
            return Err("airframe outside supported range or unable to hover");
        }
        // Principal moments of a physical body satisfy the triangle inequalities.
        let i = self.inertia;
        if i.x > i.y + i.z || i.y > i.z + i.x || i.z > i.x + i.y {
            return Err("invalid principal moments of inertia");
        }
        Ok(())
    }
}
