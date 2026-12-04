"""Several full Alpha twins with one collision world and one physics clock."""

from math import cos, sin, tau
from pathlib import Path
from tempfile import TemporaryDirectory

from bam.mujoco import MujocoController
import mujoco as mj
import numpy as np

from mechanical.home_pose import home_250
from simulation.expressions import Expression
from simulation.policies import PolicyBank
from simulation.twin import ActorBinding, PHYSICS_DT, SUBSTEPS, Twin, scene_path
from simulation.upstream import inference, runtime


NAMES = ("Pip", "Luna", "Timo", "Nina")
SHELL_COLORS = ("#d9d9d6", "#87b9d1", "#c5a8d7", "#99c7a6")
ARENA_RADIUS_M = .82


def build_world(count: int):
    child_names = ("", *(f"__duck{i}" for i in range(2, count + 1)))
    spec = mj.MjSpec.from_file(str(scene_path("becco")))
    spec.copy_during_attach = True
    for i, suffix in enumerate(child_names[1:], 1):
        frame = spec.worldbody.add_frame(pos=(.45 * i, 0, 0))
        actor = frame.attach_body(spec.body("trunk_base"), "", suffix)
        color = bytes.fromhex(SHELL_COLORS[i][1:])
        shell = spec.add_material(name=f"shell{suffix}", rgba=[*(value / 255 for value in color), 1])
        for geom in actor.find_all(mj.mjtObj.mjOBJ_GEOM):
            if geom.material == "top_head_shell_material":
                geom.material = shell.name
    spec.meshdir = str((Path(spec.modelfiledir) / spec.meshdir).resolve())
    upstream = inference()
    # Reuse Pollen's motor conversion for the assembled MuJoCo spec.
    with TemporaryDirectory(prefix="microduck-vita-") as folder:
        scene = Path(folder) / "vita.xml"
        scene.write_text(spec.to_xml(), encoding="utf-8")
        model, data, controller, all_motors = upstream.load_mujoco_with_bam(
            str(scene), upstream.load_bam_model(upstream.BAM_KP_FW, 7.4, None),
            PHYSICS_DT, .10, upstream.BAM_VIN_MIN,
        )
    bindings = []
    for suffix in child_names:
        expected = {name + suffix for name in runtime()[0].JOINT_NAMES}
        motors = tuple(name for name in all_motors if name in expected)
        if count > 1:
            battery = upstream.load_bam_model(upstream.BAM_KP_FW, 7.4, None)
            controller = MujocoController(battery, motors, model, data, vin_drop_gain=.10,
                                          vin_min=upstream.BAM_VIN_MIN)
        bindings.append(ActorBinding(model, data, controller, motors, suffix))
    return model, data, bindings


class DuckWorld:
    scene_name = "vita"

    def __init__(self, count: int, bank: PolicyBank | None = None) -> None:
        if count not in range(1, len(NAMES) + 1):
            raise ValueError("Scegli da uno a quattro paperotti.")
        bank = bank or PolicyBank()
        self.model, self.data, bindings = build_world(count)
        self.actors = tuple(Twin("becco", bank=bank, home_pose="250mm", binding=binding) for binding in bindings)
        first = self.actors[0]
        self.trunk = first.trunk
        self.visual_geoms = np.concatenate([actor.visual_geoms for actor in self.actors])
        self.geom_owner = np.full(self.model.ngeom, -1, dtype=int)
        for i, actor in enumerate(self.actors):
            self.geom_owner[actor.robot_geoms] = i
        initial = self.model.qpos0.copy()
        initial[first.root_q + 2] = runtime()[0].HOME_TRUNK_Z
        initial[first.qpos] = first.home
        home = home_250(first, initial)
        self.home_root = home[first.root_q:first.root_q + 7].copy()
        self.home_motors = home[first.motor_q].copy()
        self.reset()

    def reset(self) -> None:
        mj.mj_resetData(self.model, self.data)
        count = len(self.actors)
        radius = {1: 0., 2: .37, 3: .40, 4: .43}[count]
        for index, actor in enumerate(self.actors):
            angle = tau * index / count + .26
            heading = angle + tau / 2 + (-1) ** index * .11 if count > 1 else .28
            root = self.home_root.copy()
            root[:2] += radius * np.array([cos(angle), sin(angle)])
            root[3:7] = cos(heading / 2), 0., 0., sin(heading / 2)
            self.data.qpos[actor.root_q:actor.root_q + 7] = root
            self.data.qpos[actor.motor_q] = self.home_motors
            actor.reset_controller()
        mj.mj_forward(self.model, self.data)

    def step(self, commands: tuple[tuple[Expression | None, tuple[float, float] | None], ...]) -> None:
        for actor, (expression, gaze) in zip(self.actors, commands, strict=True):
            actor.prepare_step(expression, gaze)
        for _ in range(SUBSTEPS):
            for actor in self.actors:
                if actor.torque:
                    actor._update_bam()
            mj.mj_step(self.model, self.data)
            for actor in self.actors:
                actor.record_work()
        mj.mj_forward(self.model, self.data)
        for actor in self.actors:
            actor.finish_step()
        try:
            self.actors[0].check_physics()
        except FloatingPointError:
            for actor in self.actors[1:]:
                actor.cut_torque()
            raise

    def contact_forces(self) -> dict[tuple[int, int], float]:
        collisions = {}
        wrench = np.empty(6)
        for index, contact in enumerate(self.data.contact):
            pair = tuple(sorted(map(int, self.geom_owner[[contact.geom1, contact.geom2]])))
            if pair[0] < 0 or pair[0] == pair[1] or contact.efc_address < 0:
                continue
            mj.mj_contactForce(self.model, self.data, index, wrench)
            collisions[pair] = collisions.get(pair, 0.) + float(wrench[0])
        return collisions
