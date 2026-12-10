use glam::Vec3;

/// Earliest t in [0, limit] where |offset + t * delta| <= radius.
pub(crate) fn sphere_entry(offset: Vec3, delta: Vec3, radius: f32, limit: f32) -> Option<f32> {
    let clearance = offset.length_squared() - radius * radius;
    if clearance <= 0.0 {
        return Some(0.0);
    }
    let approach = -offset.dot(delta);
    if approach <= 0.0 {
        return None;
    }
    let discriminant = approach * approach - delta.length_squared() * clearance;
    if discriminant < 0.0 {
        return None;
    }
    let entry = clearance / (approach + discriminant.sqrt());
    (entry <= limit).then_some(entry)
}
