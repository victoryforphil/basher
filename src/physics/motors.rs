use super::{Airframe, DT};

pub(crate) struct Motors([f32; 4]);

impl Motors {
    pub fn hovering(frame: &Airframe) -> Self {
        Self([frame.hover_fraction().sqrt(); 4])
    }

    pub fn thrust(&mut self, frame: &Airframe, demand: [f32; 4]) -> [f32; 4] {
        let response = 1.0 - (-DT / frame.rotor_lag_s).exp();
        for (motor, target) in self.0.iter_mut().zip(demand) {
            *motor += (target.sqrt() - *motor) * response;
        }
        self.0.map(|speed| speed * speed * frame.motor_thrust_n)
    }
}
