use basher::{render_rgb, Outcome, Scene, Sim, DT, HOVER};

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
fn collective_step_velocity_matches_rotor_speed_response() {
    for lag in [0.001, 0.025, 0.1, 1.0] {
        for demand in [0.2_f32, 0.8] {
            let mut scene = course();
            scene.airframe.rotor_lag_s = lag;
            scene.airframe.drag = glam::Vec3::ZERO;
            let hover_speed = f64::from(scene.airframe.hover_fraction()).sqrt();
            let target_speed = f64::from(demand).sqrt();
            let max_accel =
                4.0 * f64::from(scene.airframe.motor_thrust_n) / f64::from(scene.airframe.mass_kg);
            let mut sim = Sim::new(scene, 240).unwrap();
            let gap = hover_speed - target_speed;
            let tau = f64::from(lag);
            for tick in 1..=60 {
                // Integrate the continuous step response from reset, independent of tick updates.
                let time = f64::from(tick) * f64::from(DT);
                let speed_squared_integral = f64::from(demand) * time
                    - 2.0 * target_speed * gap * tau * (-time / tau).exp_m1()
                    - gap * gap * tau * 0.5 * (-2.0 * time / tau).exp_m1();
                let expected_velocity = max_accel * speed_squared_integral - 9.81 * time;
                sim.step([demand; 4], 1).unwrap();
                let actual = f64::from(sim.state().velocity.z);
                assert!((actual - expected_velocity).abs() < 1e-5,
                    "lag={lag}, demand={demand}, tick={tick}: expected {expected_velocity}, got {actual}");
            }
        }
    }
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

fn thin_wall_course() -> Scene {
    let mut scene = course();
    scene.airframe.mass_kg = 0.1;
    scene.airframe.drag.x = 0.6;
    scene.wind.x = 120.0;
    scene.obstacles.truncate(1);
    scene.obstacles[0].min = glam::vec3(0.17, -1.0, 0.0);
    scene.obstacles[0].max = glam::vec3(0.18, 1.0, 2.0);
    scene
}

#[test]
fn swept_body_stops_at_thin_wall_but_clears_rounded_corner() {
    let mut scene = thin_wall_course();
    let hover = [scene.airframe.hover_fraction(); 4];
    let mut hit = Sim::new(scene.clone(), 8).unwrap();
    hit.step(hover, 1).unwrap();
    assert_eq!(hit.outcome(), Some(Outcome::Collision));
    assert!((hit.state().position.x - 0.02).abs() < 1e-5);

    scene.spawn.y = 1.12;
    scene.spawn.z = 2.12;
    let mut miss = Sim::new(scene, 8).unwrap();
    miss.step(hover, 1).unwrap();
    assert_eq!(miss.outcome(), None);
    assert!(miss.state().position.x > 0.33);
}

#[test]
fn first_crossing_sets_terminal_position_outcome_and_reward() {
    let scene = thin_wall_course();
    let hover = [scene.airframe.hover_fraction(); 4];
    let mut clear = scene.clone();
    clear.obstacles.clear();
    let mut free_flight = Sim::new(clear, 8).unwrap();
    free_flight.step(hover, 1).unwrap();
    assert!(free_flight.state().position.x > 0.04);

    // Wall contact is at x=0.02; the goal's near boundary is 0.35 m before its center.
    for (goal_x, outcome, stop_x, expected_reward) in [
        (0.36, Outcome::Goal, 0.01, 10.01),
        (0.39, Outcome::Collision, 0.02, -9.98),
    ] {
        let mut course = scene.clone();
        course.goal = glam::vec3(goal_x, 0.0, 1.0);
        let mut sim = Sim::new(course, 8).unwrap();
        let reward = sim.step(hover, 8).unwrap();
        assert_eq!(sim.ticks(), 1);
        assert_eq!(sim.outcome(), Some(outcome));
        assert!(sim.state().position.distance(glam::vec3(stop_x, 0.0, 1.0)) < 1e-5);
        assert!((reward - expected_reward).abs() < 1e-5);
    }
}
