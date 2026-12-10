use glam::Vec3;

const HORIZON: Vec3 = Vec3::new(201.0, 216.0, 220.0);

fn rgb(color: Vec3) -> [u8; 3] {
    color.to_array().map(|v| v as u8)
}

pub fn sky(ray: Vec3) -> [u8; 3] {
    let elevation = ray.normalize().z.clamp(0.0, 1.0);
    rgb(HORIZON.lerp(Vec3::new(66.0, 133.0, 193.0), elevation.sqrt()))
}

pub fn haze(color: [u8; 3], depth: f32) -> [u8; 3] {
    let tint = Vec3::from_array(color.map(f32::from));
    rgb(tint.lerp(HORIZON, depth / (depth + 36.0)))
}

pub fn ground(point: Vec3) -> [u8; 3] {
    if (point.x.floor() + point.y.floor()).rem_euclid(2.0) < 1.0 {
        [77, 92, 75]
    } else {
        [108, 121, 98]
    }
}

pub fn wall(point: Vec3, face: usize) -> [u8; 3] {
    let across = if face == 0 { point.y } else { point.x };
    let up = if face == 2 { point.y } else { point.z };
    if up.rem_euclid(1.0) < 0.06 || across.rem_euclid(1.0) < 0.035 {
        return [215, 201, 169];
    }
    [[159, 90, 66], [190, 116, 81], [224, 151, 109]][face]
}
