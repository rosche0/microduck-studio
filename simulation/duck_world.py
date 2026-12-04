"""Several full Alpha twins with one collision world and one physics clock."""

from colorsys import hsv_to_rgb
from math import ceil, cos, sin, sqrt, tau
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from bam.mujoco import MujocoController
import mujoco as mj
import numpy as np

from mechanical.home_pose import home_250
from simulation.expressions import Expression
from simulation.policies import PolicyBank
from simulation.route import Kind, Prop, RADIUS, attach_props
from simulation.twin import ActorBinding, PHYSICS_DT, SUBSTEPS, Twin, scene_path
from simulation.upstream import inference, runtime


NAMES = ("Pip", "Luna", "Timo", "Nina")
SHELL_COLORS = ("#d9d9d6", "#87b9d1", "#c5a8d7", "#99c7a6")
ARENA_RADIUS_M = .82


def duck_name(index: int) -> str:
    return NAMES[index] if index < len(NAMES) else f"Paperotto {index + 1}"


def duck_color(index: int) -> str:
    if index < len(SHELL_COLORS):
        return SHELL_COLORS[index]
    return "#" + "".join(f"{round(channel * 255):02x}" for channel in hsv_to_rgb(index * .618034 % 1, .40, .88))


def compatible_size(count: int) -> None:
    if count < 1:
        raise ValueError("Inserisci almeno un paperotto.")
    if os.name == "nt":
        from ctypes import Structure, byref, c_uint32, c_uint64, sizeof, windll

        class Memory(Structure):
            _fields_ = [("length", c_uint32), ("load", c_uint32), ("total", c_uint64),
                        ("available", c_uint64), ("paging", c_uint64), ("paging_free", c_uint64),
                        ("virtual", c_uint64), ("virtual_free", c_uint64), ("extended_free", c_uint64)]

        memory = Memory()
        memory.length = sizeof(memory)
        available = memory.available if windll.kernel32.GlobalMemoryStatusEx(byref(memory)) else 0
    else:
        available = os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    estimated = 128 * 1024**2 + count * 8 * 1024**2
    if available and estimated > available * .7:
        raise ValueError(f"{count:,} paperotti richiedono più memoria libera. Riduci il numero nella scena.")


def spawn_poses(count: int) -> tuple[tuple[float, float, float], ...]:
    groups = ceil(count / 4)
    columns = ceil(sqrt(groups))
    rows = ceil(groups / columns)
    starts = []
    for group in range(groups):
        n = min(count - group * 4, 4)
        cx = (group % columns - (columns - 1) / 2) * 1.38
        cy = (group // columns - (rows - 1) / 2) * 1.38
        radius = {1: 0., 2: .37, 3: .40, 4: .43}[n]
        for index in range(n):
            angle = tau * index / n + .26
            heading = angle + tau / 2 + (-1) ** index * .11 if n > 1 else .28
            starts.append((cx + radius * cos(angle), cy + radius * sin(angle), heading))
    return tuple(starts)


def clear_starts(count: int, props: tuple[Prop, ...]) -> tuple[tuple[float, float, float], ...]:
    starts = list(spawn_poses(count))
    for index, (x, y, heading) in enumerate(starts):
        footprint = np.asarray((x, y))
        if all(np.linalg.norm(footprint - prop.xy) > RADIUS[prop.kind] + .10 for prop in props):
            continue
        others = np.asarray([(a, b) for i, (a, b, _) in enumerate(starts) if i != index]).reshape(-1, 2)
        ring = 1
        while True:
            for step in range(12):
                angle = step * tau / 12
                candidate = footprint + ring * .15 * np.array([cos(angle), sin(angle)])
                if (all(np.linalg.norm(candidate - prop.xy) > RADIUS[prop.kind] + .10 for prop in props)
                        and np.all(np.linalg.norm(others - candidate, axis=1) > .27)):
                    starts[index] = (*map(float, candidate), heading)
                    break
            else:
                ring += 1
                continue
            break
    return tuple(starts)


def build_world(count: int, props: tuple[Prop, ...]):
    child_names = ("", *(f"__duck{i}" for i in range(2, count + 1)))
    spec = mj.MjSpec.from_file(str(scene_path("becco")))
    spec.copy_during_attach = True
    starts = spawn_poses(count)
    for i, suffix in enumerate(child_names[1:], 1):
        frame = spec.worldbody.add_frame(pos=(*starts[i][:2], 0))
        actor = frame.attach_body(spec.body("trunk_base"), "", suffix)
        color = bytes.fromhex(duck_color(i)[1:])
        shell = spec.add_material(name=f"shell{suffix}", rgba=[*(value / 255 for value in color), 1])
        for geom in actor.find_all(mj.mjtObj.mjOBJ_GEOM):
            if geom.material == "top_head_shell_material":
                geom.material = shell.name
    attach_props(spec, props)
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

    def __init__(self, count: int, bank: PolicyBank | None = None, props: tuple[Prop, ...] = ()) -> None:
        compatible_size(count)
        self.props = props
        self.starts = clear_starts(count, props)
        extent = [(x, y) for x, y, _ in self.starts] + [(p.x, p.y) for p in props]
        self.bounds = np.maximum(ARENA_RADIUS_M, np.max(np.abs(extent), axis=0) + .47)
        if count <= 4 and not props:
            self.bounds[:] = ARENA_RADIUS_M
        bank = bank or PolicyBank()
        self.model, self.data, bindings = build_world(count, props)
        self.actors = tuple(Twin("becco", bank=bank, home_pose="250mm", binding=binding) for binding in bindings)
        first = self.actors[0]
        self.trunk = first.trunk
        self.visual_geoms = np.concatenate([actor.visual_geoms for actor in self.actors])
        self.geom_owner = np.full(self.model.ngeom, -1, dtype=int)
        for i, actor in enumerate(self.actors):
            self.geom_owner[actor.robot_geoms] = i
        self.geom_prop = np.full(self.model.ngeom, -1, dtype=int)
        for geom in range(self.model.ngeom):
            name = self.model.geom(geom).name
            if name.startswith("prop_"):
                self.geom_prop[geom] = int(name.split("_", maxsplit=2)[1])
        self.ball_bodies = {i: self.model.body(f"prop_{i}_ball").id for i, p in enumerate(props)
                            if p.kind is Kind.BALL}
        initial = self.model.qpos0.copy()
        initial[first.root_q + 2] = runtime()[0].HOME_TRUNK_Z
        initial[first.qpos] = first.home
        home = home_250(first, initial)
        self.home_root = home[first.root_q:first.root_q + 7].copy()
        self.home_motors = home[first.motor_q].copy()
        self.reset()

    def reset(self) -> None:
        mj.mj_resetData(self.model, self.data)
        for actor, (x, y, heading) in zip(self.actors, self.starts, strict=True):
            root = self.home_root.copy()
            root[:2] += (x, y)
            root[3:7] = cos(heading / 2), 0., 0., sin(heading / 2)
            self.data.qpos[actor.root_q:actor.root_q + 7] = root
            self.data.qpos[actor.motor_q] = self.home_motors
            actor.reset_controller()
        mj.mj_forward(self.model, self.data)

    def step(self, commands: tuple[tuple[Expression | None, tuple[float, float] | None], ...]) -> None:
        started = self.data.time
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
            self.actors[0].check_physics(started)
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

    def prop_position(self, index: int) -> np.ndarray:
        if index in self.ball_bodies:
            return self.data.xpos[self.ball_bodies[index], :2].copy()
        return self.props[index].xy

    def prop_contacts(self) -> dict[tuple[int, int], float]:
        collisions = {}
        wrench = np.empty(6)
        for index, contact in enumerate(self.data.contact):
            left, right = contact.geom1, contact.geom2
            actor, prop = self.geom_owner[left], self.geom_prop[right]
            if actor < 0:
                actor, prop = self.geom_owner[right], self.geom_prop[left]
            if actor < 0 or prop < 0 or contact.efc_address < 0:
                continue
            mj.mj_contactForce(self.model, self.data, index, wrench)
            pair = int(actor), int(prop)
            collisions[pair] = collisions.get(pair, 0.) + float(wrench[0])
        return collisions
