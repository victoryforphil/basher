mod airframe;
mod dynamics;
mod motors;
mod state;
pub use airframe::Airframe;
pub(crate) use dynamics::integrate;
pub(crate) use motors::Motors;
pub use state::State;

pub const DT: f32 = 1.0 / 240.0;
const MASS: f32 = 0.8;
const MAX_THRUST: f32 = 4.5;
pub const HOVER: f32 = MASS * 9.81 / (4.0 * MAX_THRUST);
