"""Build CR_XOX_ClinchIK: full-body IK (PBIK) that pulls hand_l / hand_r to world-space target controls (task 5.3).

Controls: ctrl_hand_l, ctrl_hand_r (transform; set every frame by whoever drives the clinch, e.g. to the defender's
grab_neck socket), ik_alpha (float, 0 = animation untouched, 1 = hands on target).
Graph: BeginExecution -> PBIK(root=pelvis, effectors hand_l/hand_r <- GetTransform(control, global), alpha <- ik_alpha)
Writes Tools/ue/out/clinch_ik_build.json (pins actually found, link results).
"""
import json
import os
import unreal

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PATH = "/Game/Characters/_Shared/Rigs/CR_XOX_ClinchIK"
eal = unreal.EditorAssetLibrary
rep = {"steps": []}


def step(msg, fn):
    try:
        r = fn()
        rep["steps"].append([msg, "ok"])
        return r
    except Exception as e:
        rep["steps"].append([msg, f"FAIL: {e}"])
        return None


if eal.does_asset_exist(PATH):
    eal.delete_asset(PATH)
rig = unreal.ControlRigBlueprintFactory.create_new_control_rig_asset(PATH)
hc = rig.get_hierarchy_controller()
step("import bones", lambda: hc.import_bones_from_asset("/Game/Characters/_Shared/SKEL_Fighter", "None", True, False, True))
rep["bones"] = len(rig.get_hierarchy().get_bones())


def add_ctrl(name, ctype, default=None):
    s = unreal.RigControlSettings()
    s.set_editor_property("control_type", ctype)
    v = unreal.RigControlValue()
    return hc.add_control(name, unreal.RigElementKey(), s, v, True, False)


step("ctrl_hand_l", lambda: add_ctrl("ctrl_hand_l", unreal.RigControlType.EULER_TRANSFORM))
step("ctrl_hand_r", lambda: add_ctrl("ctrl_hand_r", unreal.RigControlType.EULER_TRANSFORM))
step("ik_alpha", lambda: add_ctrl("ik_alpha", unreal.RigControlType.FLOAT))

c = rig.get_controller_by_name("RigVMModel") or rig.get_or_create_controller()
V = unreal.Vector2D
step("BeginExecution", lambda: c.add_unit_node_from_struct_path("/Script/ControlRig.RigUnit_BeginExecution", "Execute", V(0, 0), "BeginExecution"))
step("PBIK", lambda: c.add_unit_node_from_struct_path("/Script/PBIK.RigUnit_PBIK", "Execute", V(700, 0), "PBIK"))
for side, y in (("l", 300), ("r", 500)):
    step(f"Get_{side}", lambda side=side, y=y: c.add_unit_node_from_struct_path(
        "/Script/ControlRig.RigUnit_GetTransform", "Execute", V(300, y), f"Get_{side}"))
step("GetAlpha", lambda: c.add_unit_node_from_struct_path("/Script/ControlRig.RigUnit_GetControlFloat", "Execute", V(300, 700), "GetAlpha"))
step("effector 0", lambda: c.add_array_pin("PBIK.Effectors"))
step("effector 1", lambda: c.add_array_pin("PBIK.Effectors"))


def pins(node_name):
    out = []
    n = c.get_graph().find_node(node_name)

    def walk(p):
        out.append(p.get_pin_path())
        for sp in p.get_sub_pins():
            walk(sp)
    for p in (n.get_pins() if n else []):
        walk(p)
    return out


rep["pins"] = {n: [p for p in pins(n) if "Settings." not in p and "BoneSettings" not in p and "Debug" not in p]
               for n in ("BeginExecution", "PBIK", "Get_l", "GetAlpha")}
open(os.path.join(ROOT, "Tools", "ue", "out", "clinch_ik_build.json"), "w").write(json.dumps(rep, indent=1, default=str))
eal.save_asset(PATH, only_if_is_dirty=False)
unreal.log("[XOX] clinch ik stage 1 done")

# ---------------- stage 2: wiring ----------------
def setv(pin, val):
    return step(f"set {pin}={val}", lambda: c.set_pin_default_value(pin, str(val), True, True, False))


def link(a, b):
    return step(f"link {a}->{b}", lambda: c.add_link(a, b, True))


link("BeginExecution.ExecutePin", "PBIK.ExecutePin")
setv("PBIK.Root", "pelvis")
for i, side in enumerate(("l", "r")):
    setv(f"PBIK.Effectors.{i}.Bone", f"hand_{side}")
    setv(f"Get_{side}.Item.Type", "Control")
    setv(f"Get_{side}.Item.Name", f"ctrl_hand_{side}")
    setv(f"Get_{side}.Space", "GlobalSpace")
    link(f"Get_{side}.Transform", f"PBIK.Effectors.{i}.Transform")
    setv(f"PBIK.Effectors.{i}.RotationAlpha", 0.0)       # keep the animated hand orientation
    setv(f"PBIK.Effectors.{i}.StrengthAlpha", 1.0)
    setv(f"PBIK.Effectors.{i}.PullChainAlpha", 0.35)  # some lean into the reach, but the pelvis stays pinned
    setv(f"PBIK.Effectors.{i}.ChainDepth", 5)         # hand <- lowerarm <- upperarm <- clavicle <- spine_05 <- spine_04
    link("GetAlpha.FloatValue", f"PBIK.Effectors.{i}.PositionAlpha")
setv("GetAlpha.Control", "ik_alpha")
setv("PBIK.Settings.RootBehavior", "PinToInput")     # pelvis stays on the animation; the arms do the reaching
step("recompile", lambda: rig.recompile_vm())
rep["links"] = [s for s in rep["steps"] if s[0].startswith("link")]
open(os.path.join(ROOT, "Tools", "ue", "out", "clinch_ik_build.json"), "w").write(json.dumps(rep, indent=1, default=str))
eal.save_asset(PATH, only_if_is_dirty=False)
unreal.log("[XOX] clinch ik built")
