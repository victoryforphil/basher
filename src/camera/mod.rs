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

enum Surface {
    Sky,
    Ground,
    Wall(usize),
    Goal,
}

fn pixel(scene: &Scene, origin: Vec3, ray: Vec3) -> [u8; 3] {
    let (mut depth, mut surface) = if ray.z < 0.0 {
        (-origin.z / ray.z, Surface::Ground)
    } else {
        (f32::INFINITY, Surface::Sky)
    };
    for obstacle in &scene.obstacles {
        if let Some((t, face)) = box_hit(origin, ray, obstacle) {
            if t < depth {
                depth = t;
                surface = Surface::Wall(face);
            }
        }
    }
    let delta = scene.goal - origin;
    let center = delta.dot(ray) / ray.length_squared();
    let chord = GOAL_RADIUS.powi(2) - (delta - center * ray).length_squared();
    if chord >= 0.0 {
        let half = (chord / ray.length_squared()).sqrt();
        if center + half > 0.0 && center - half < depth {
            depth = (center - half).max(0.0);
            surface = Surface::Goal;
        }
    }
    let color = match surface {
        Surface::Sky => return material::sky(ray),
        Surface::Ground => material::ground(origin + depth * ray),
        Surface::Wall(face) => material::wall(origin + depth * ray, face),
        Surface::Goal => [55, 238, 153],
    };
    material::haze(color, depth)
}

/// Row-major RGB8 from the scene's pinhole camera.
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
            frame.extend_from_slice(&pixel(scene, origin, ray));
        }
    }
    Ok(frame)
}
