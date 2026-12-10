mod material;
mod mount;
pub use mount::Camera;

use crate::{episode::GOAL_RADIUS, Obstacle, Scene, State};
use glam::Vec3;

fn box_hit(origin: Vec3, ray: Vec3, b: &Obstacle) -> Option<(f32, usize)> {
    let mut near = 0.0;
    let mut far = f32::INFINITY;
    let mut face = 0;
    for axis in 0..3 {
        if ray[axis].abs() < 1e-7 {
            if origin[axis] < b.min[axis] || origin[axis] > b.max[axis] {
                return None;
            }
            continue;
        }
        let a = (b.min[axis] - origin[axis]) / ray[axis];
        let z = (b.max[axis] - origin[axis]) / ray[axis];
        if a.min(z) > near {
            near = a.min(z);
            face = axis;
        }
        far = far.min(a.max(z));
    }
    (far >= near).then_some((near, face))
}

/// Row-major RGB8, pinhole camera with a 90-degree horizontal field of view.
pub fn render_rgb(
    scene: &Scene,
    state: State,
    width: usize,
    height: usize,
) -> Result<Vec<u8>, &'static str> {
    if !(1..=1920).contains(&width) || !(1..=1080).contains(&height) {
        return Err("frame size must be within 1x1 to 1920x1080");
    }
    let mut frame = Vec::with_capacity(width * height * 3);
    let origin = state.position;
    let half_span = (scene.camera.horizontal_fov_deg.to_radians() * 0.5).tan();
    let scale = 2.0 * half_span / width as f32;
    let orientation =
        state.attitude * glam::Quat::from_rotation_y(-scene.camera.tilt_deg.to_radians());
    for y in 0..height {
        for x in 0..width {
            let ray = orientation
                * Vec3::new(
                    1.0,
                    half_span - (x as f32 + 0.5) * scale,
                    (height as f32 * 0.5 - y as f32 - 0.5) * scale,
                );
            let mut color = material::sky(ray);
            let mut depth = f32::INFINITY;
            if ray.z < 0.0 {
                depth = -origin.z / ray.z;
                let p = origin + depth * ray;
                color = if (p.x.floor() + p.y.floor()).rem_euclid(2.0) < 1.0 {
                    [77, 92, 75]
                } else {
                    [108, 121, 98]
                };
            }
            for b in &scene.obstacles {
                if let Some((t, face)) = box_hit(origin, ray, b) {
                    if t < depth {
                        depth = t;
                        color = material::wall(origin + ray * t, face);
                    }
                }
            }
            let delta = scene.goal - origin;
            let center = delta.dot(ray) / ray.length_squared();
            let chord = GOAL_RADIUS.powi(2) - (delta - center * ray).length_squared();
            if chord >= 0.0 {
                let half = (chord / ray.length_squared()).sqrt();
                if center + half > 0.0 && center - half < depth {
                    color = [55, 238, 153];
                    depth = (center - half).max(0.0);
                }
            }
            if depth.is_finite() {
                color = material::haze(color, depth);
            }
            frame.extend_from_slice(&color);
        }
    }
    Ok(frame)
}
