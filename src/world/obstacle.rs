use glam::Vec3;
use serde::Deserialize;

#[derive(Clone, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Obstacle {
    pub min: Vec3,
    pub max: Vec3,
}

impl Obstacle {
    pub(crate) fn sweep(&self, start: Vec3, end: Vec3, radius: f32) -> Option<f32> {
        if (start.min(end) - radius).cmpgt(self.max).any()
            || (start.max(end) + radius).cmplt(self.min).any()
        {
            return None;
        }
        let delta = end - start;
        // Between successive face planes the nearest feature is fixed. Its
        // separation from the moving center is linear on that interval.
        let mut times = [1.0; 8];
        times[0] = 0.0;
        let mut count = 2;
        for axis in 0..3 {
            if delta[axis] != 0.0 {
                for plane in [self.min[axis], self.max[axis]] {
                    let t = (plane - start[axis]) / delta[axis];
                    if t > 0.0 && t < 1.0 {
                        times[count] = t;
                        count += 1;
                    }
                }
            }
        }
        times[..count].sort_unstable_by(f32::total_cmp);
        for interval in times[..count].windows(2) {
            let (a, b) = (interval[0], interval[1]);
            let p = start + a * delta;
            let mid = start + (0.5 * (a + b)) * delta;
            let outside = mid.cmplt(self.min) | mid.cmpgt(self.max);
            let slope = Vec3::select(outside, delta, Vec3::ZERO);
            let offset = p - p.clamp(self.min, self.max);
            if let Some(t) = super::sweep::sphere_entry(offset, slope, radius, b - a) {
                return Some(a + t);
            }
        }
        None
    }
}
