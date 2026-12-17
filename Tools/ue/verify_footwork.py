"""Run with Play in Editor active in FootworkDrill. Executes the live Blueprint."""
import json
import math
import unreal as u

g = u.GameplayStatics
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
assert world and world.get_name().endswith("FootworkDrill"), "Play FootworkDrill first"
driver, = g.get_all_actors_with_tag(world, "FootworkDriver")
red = driver.get_editor_property("RedFighter")
white = driver.get_editor_property("WhiteFighter")
assert g.get_player_pawn(world, 0) == red
assert len(g.get_all_actors_of_class(world, red.get_class())) == 2
camera = driver.get_editor_property("DrillCamera")
assert (g.get_player_camera_manager(world, 0).get_camera_location() - camera.get_actor_location()).length() < 1
for f in [red, white]:
    assert f.mesh.get_socket_location("hand_l").z > 95
    assert f.mesh.get_socket_location("hand_r").z > 95


def pos(f):
    return f.get_actor_location().to_tuple()


def distance():
    return math.dist(pos(red), pos(white))


def reset():
    driver.call_method("StepFootwork", (1., 1., 1/60, True))
    assert math.dist(pos(red), (112, 0, 82.65)) < .01
    assert math.dist(pos(white), (-112, 0, 82.65)) < .01
    assert abs(white.get_actor_rotation().yaw) < .01
    assert abs(abs(red.get_actor_rotation().yaw)-180) < .01


def run(forward, lateral, ticks, fps=60):
    for _ in range(ticks):
        old = pos(red)
        driver.call_method("StepFootwork", (float(forward), float(lateral), 1/fps, False))
        x, y, z = pos(red)
        assert max(abs(x), abs(y)) <= 270.01 and abs(z-82.65) < .01
        assert math.dist(old, pos(red)) <= 220/fps+.001
        assert distance() >= 59.99 and math.dist(pos(white), (-112, 0, 82.65)) < .01
        for f, other in [(red, white), (white, red)]:
            expected = u.MathLibrary.find_look_at_rotation(f.get_actor_location(), other.get_actor_location())
            assert abs((expected.yaw-f.get_actor_rotation().yaw+180) % 360-180) < .1


def verify():
    data = {}
    for fps in (30, 60, 120):
        reset()
        run(1, 0, fps//2, fps)
        assert abs(distance()-114) < .05
        data[f"range_{fps}"] = round(distance(), 3)
    run(1, 0, 180)
    data["contact"] = round(distance(), 3)
    assert abs(distance()-60) < .01
    run(0, 1, 1)
    assert pos(red)[1] < -3
    run(-1, 0, 1)
    assert distance() > 63
    reset()
    run(-1, 0, 180)
    data["retreat"] = pos(red)[0]
    assert abs(pos(red)[0]-270) < .01
    for sign in [-1, 1]:
        reset()
        run(0, sign, 60)
        assert abs(distance()-224) < 6 and pos(red)[1]*sign < -100
        data[f"orbit_{sign}"] = round(distance(), 3)
        run(0, sign, 70)
        assert pos(red)[0] < pos(white)[0], "failed to change sides"
    reset()
    run(1, 1, 1)
    data["diagonal_speed"] = round(60*math.dist(pos(red), (112, 0, 82.65)), 3)
    assert abs(data["diagonal_speed"]-220) < .01
    stopped = pos(red)
    run(0, 0, 5)
    assert math.dist(stopped, pos(red)) < .01
    driver.set_editor_property("WhiteFighter", None)
    driver.call_method("StepFootwork", (1., 0., 1/60, False))
    assert math.dist(stopped, pos(red)) < .01
    return data


try:
    results = verify()
finally:
    driver.set_editor_property("WhiteFighter", white)
    reset()
u.log("[XOX] Footwork passed " + json.dumps(results))
