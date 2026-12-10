use super::{Airframe, State, DT};
use glam::{Quat, Vec3};

pub(crate) fn integrate(state: &mut State, frame: &Airframe, thrust: [f32; 4], wind: Vec3) {
    let [fl, fr, rr, rl] = thrust;
    let torque = Vec3::new(
        0.10 * (fl + rl - fr - rr),
        0.10 * (rr + rl - fl - fr),
        0.013 * (fl + rr - fr - rl),
    );
    let inertia = frame.inertia;
    // Advance angular momentum in the world frame; a change in body axes
    // alone must not create angular momentum.
    let momentum = inertia * state.body_rates + DT * (torque - 0.003 * state.body_rates);
    let world_momentum = state.attitude * momentum;
    let rotation = Quat::from_scaled_axis(momentum / inertia * DT);
    state.attitude = (state.attitude * rotation).normalize();
    state.body_rates = (state.attitude.conjugate() * world_momentum) / inertia;
    let air = state.attitude.conjugate() * (state.velocity - wind);
    // Exact decay under quadratic drag with the body axes held over one tick.
    let damped = air / (Vec3::ONE + DT * frame.drag * air.abs() / frame.mass_kg);
    state.velocity += state.attitude * (damped - air);
    let lift = state.attitude * Vec3::Z * thrust.iter().sum::<f32>();
    state.velocity += DT * (lift / frame.mass_kg - Vec3::Z * 9.81);
    state.position += DT * state.velocity;
}
