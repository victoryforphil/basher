use super::{Airframe, DT};

pub(crate) struct Motors {
    speed: [f64; 4],
    max_thrust: f64,
    response: f64,
    mean_decay: f64,
    mean_squared_decay: f64,
}

impl Motors {
    pub fn hovering(frame: &Airframe) -> Self {
        let interval = f64::from(DT) / f64::from(frame.rotor_lag_s);
        let response = -(-interval).exp_m1();
        Self {
            speed: [f64::from(frame.hover_fraction()).sqrt(); 4],
            max_thrust: f64::from(frame.motor_thrust_n),
            response,
            mean_decay: response / interval,
            mean_squared_decay: -(-2.0 * interval).exp_m1() / (2.0 * interval),
        }
    }

    pub fn mean_thrust(&mut self, demand: [f32; 4]) -> [f32; 4] {
        std::array::from_fn(|i| {
            let target = f64::from(demand[i]).sqrt();
            let gap = self.speed[i] - target;
            self.speed[i] -= gap * self.response;
            // Speed is target + gap * exp(-t / lag); integrate its square over the tick.
            let mean_speed_squared = target * target
                + 2.0 * target * gap * self.mean_decay
                + gap * gap * self.mean_squared_decay;
            (self.max_thrust * mean_speed_squared) as f32
        })
    }
}
