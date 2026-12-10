use basher::{render_rgb, Outcome, Scene, Sim, HOVER};

fn course() -> Scene {
    serde_json::from_str(include_str!("../scenes/course.json")).unwrap()
}

#[test]
fn level_hover_holds_until_time_limit() {
    let mut sim = Sim::new(course(), 240).unwrap();
    let spawn = sim.state().position;
    sim.step([HOVER; 4], 500).unwrap();
    assert!(sim.state().position.distance(spawn) < 1e-4);
    assert_eq!(sim.ticks(), 240);
    assert_eq!(sim.outcome(), Some(Outcome::Timeout));
    assert!(sim.step([HOVER; 4], 1).is_err());
}

#[test]
fn asymmetric_thrust_changes_pose_and_fpv() {
    let mut sim = Sim::new(course(), 240).unwrap();
    let frame = |sim: &Sim| render_rgb(sim.scene(), sim.state(), 64, 32).unwrap();
    let before = frame(&sim);
    sim.step([0.65, 0.3, 0.3, 0.65], 25).unwrap();
    assert!(sim.state().body_rates.x > 0.0);
    assert!(sim.state().velocity.y < 0.0);
    assert_eq!(before.len(), 64 * 32 * 3);
    assert_ne!(frame(&sim), before);
}

#[test]
fn drop_terminates_on_obstacle_before_ground() {
    let mut scene = course();
    scene.spawn = glam::vec3(3.15, -2.0, 4.0);
    let mut sim = Sim::new(scene, 1000).unwrap();
    sim.step([0.0; 4], 1000).unwrap();
    assert_eq!(sim.outcome(), Some(Outcome::Collision));
    assert!(sim.state().position.z > 3.0);
}
