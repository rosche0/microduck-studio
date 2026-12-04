"""MuJoCo reference twin with original meshes, policies and the BAM M6 actuator."""

from collections import deque
from dataclasses import dataclass
from math import atan2, cos, sin, tau
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TYPE_CHECKING
from xml.etree import ElementTree

import mujoco as mj
import numpy as np

from mechanical.home_pose import home_250
from models.paths import INSTALLED
from models.sources import SCENES
from simulation.course_layout import COURSE_SCENE, add_course
from simulation.expressions import HEAD_JOINTS, Expression
from simulation.forward_tracking import TRACKING_SCENES, ForwardTracker
from simulation.jaw import MOUTH_RANGE, ground_pick_target, model_with_mouth
from simulation.lift_layout import LIFT_SCENE, add_lift_fixture, name_contact_surfaces
from simulation.maneuver_tracking import ManeuverTracker
from simulation.policies import CONTROL_HZ, PolicyBank
from simulation.terrain_layout import TERRAIN_PREFIX, TERRAIN_SCENE, add_terrain
from simulation.upstream import inference, runtime


if TYPE_CHECKING:
    from bam.mujoco import MujocoController


SCENE_FILES = {
    "piano": "scene_backlash.xml",
    "appartamento": "scene_apartment.xml",
    "palla": "scene_ball.xml",
    "roller": "scene_rollers.xml",
    "contatti": "scene_allcollisions.xml",
    "becco": "scene_backlash.xml",
    COURSE_SCENE: "scene_backlash.xml",
    LIFT_SCENE: "scene_backlash.xml",
    TERRAIN_SCENE: "scene_backlash.xml",
}
NO_FLOOR_SCENES = {"appartamento"}
SUBSTEPS = 4
PHYSICS_DT = 1.0 / (CONTROL_HZ * SUBSTEPS)
SHELL_COLORS = {"Cream": "#f7e6cb", "Graphite": "#6c6a68", "Lavender": "#bfa9cf", "Sky": "#a9dbe8"}
BEAK_SCENES = ("becco", COURSE_SCENE, LIFT_SCENE, TERRAIN_SCENE)
FLAT_TRIAL_SCENES = {"piano", "becco"}
HOME_250_SCENES = {*FLAT_TRIAL_SCENES, COURSE_SCENE, LIFT_SCENE, TERRAIN_SCENE}
COMPOSED_SCENES = ("appartamento", "palla", *BEAK_SCENES)


def scene_path(scene: str) -> Path:
    source = SCENES / SCENE_FILES[scene]
    if scene not in COMPOSED_SCENES:
        return source
    # Compose the upstream environment with the same body used for VelStand.
    # The source keyframes have only 14 joint coordinates. HOME is set by name.
    tree = ElementTree.parse(source)
    root = tree.getroot()
    robot = next(element for element in root.findall("include") if element.get("file").startswith("robot_"))
    composed = "robot_groundcontact_backlash.xml"
    if scene in BEAK_SCENES:
        body = model_with_mouth(SCENES / composed)
        name = ".microduck-mouth-body.xml"
        if scene == LIFT_SCENE:
            body = name_contact_surfaces(body)
            name = ".microduck-lift-body.xml"
        derived = SCENES / name
        _store_derived(derived, body)
        composed = derived.name
    robot.set("file", composed)
    keyframes = root.find("keyframe")
    if keyframes is not None:
        root.remove(keyframes)
    if scene == COURSE_SCENE:
        add_course(root.find("worldbody"))
    if scene == LIFT_SCENE:
        add_lift_fixture(root)
    if scene == TERRAIN_SCENE:
        add_terrain(root.find("worldbody"))
    target = SCENES / f".microduck-{scene}.xml"
    _store_derived(target, ElementTree.tostring(root, encoding="utf-8"))
    return target


def _store_derived(target: Path, payload: bytes) -> None:
    if target.is_file() and target.read_bytes() == payload:
        return
    if INSTALLED:
        raise ValueError(f"Scena {target.name} mancante o modificata. Riesegui il setup di Microduck Studio.")
    with NamedTemporaryFile(dir=target.parent, delete=False) as pending:
        pending.write(payload)
    temporary = Path(pending.name)
    try:
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


@dataclass(frozen=True)
class ActorBinding:
    model: mj.MjModel
    data: mj.MjData
    bam: "MujocoController"
    actuators: tuple[str, ...]
    suffix: str


class Twin:
    def __init__(self, scene: str = "piano", *, voltage: float = 7.4, sag: float = 0.1,
                 delay_ticks: int = 0, encoder_backlash: bool = False, bank: PolicyBank | None = None,
                 home_pose: str = "pollen", forward_tracking: bool = True,
                 binding: ActorBinding | None = None):
        upstream = inference()
        if not (upstream.BAM_VIN_RANGE[0] <= voltage <= upstream.BAM_VIN_RANGE[1]):
            raise ValueError("Tensione fuori dal dominio BAM utilizzato nel training")
        if not (0 <= sag <= upstream.BAM_VIN_DROP_GAIN_RANGE[1] and delay_ticks in range(6)):
            raise ValueError("Caduta di tensione o ritardo fuori dall'intervallo controllato")
        if home_pose not in {"pollen", "250mm"} or (home_pose == "250mm" and scene not in HOME_250_SCENES):
            raise ValueError("Posa HOME incompatibile con questa scena")

        self.scene_name = scene
        self.home_pose = home_pose
        self.spawn_pose = None
        self.terrain_start = "ingresso"
        self.bank = bank or PolicyBank()
        self.gait = "roller" if scene == "roller" else self.bank.walk
        self.forward_tracker = ForwardTracker() if forward_tracking and scene in TRACKING_SCENES else None
        self.maneuver_tracker = ManeuverTracker() if self.forward_tracker is not None else None
        self.bank.session(self.gait)
        self.voltage = voltage
        self.sag = sag
        self.delay_ticks = delay_ticks
        self.encoder_backlash = encoder_backlash
        self.shared = binding is not None
        self.suffix = binding.suffix if binding else ""
        if binding:
            self.model, self.data, self.bam = binding.model, binding.data, binding.bam
            names = tuple(name.removesuffix(self.suffix) for name in binding.actuators)
        else:
            bam = upstream.load_bam_model(upstream.BAM_KP_FW, voltage, None)
            self.model, self.data, self.bam, names = upstream.load_mujoco_with_bam(
                str(scene_path(scene)), bam, PHYSICS_DT, sag, upstream.BAM_VIN_MIN,
            )
        self.motor_names = tuple(name for name in runtime()[0].JOINT_NAMES if name != "mouth" or scene in BEAK_SCENES)
        self.names = tuple(name for name in self.motor_names if name != "mouth")
        if set(names) != set(self.motor_names) or len(names) != len(self.motor_names):
            raise ValueError(f"Mappa di attuatori inattesa: {names}")
        self.actuators = np.array([self.model.actuator(self.qualified(name)).id for name in self.motor_names])
        self.policy_slots = np.array([i for i, name in enumerate(names) if name != "mouth"])
        self.target_order = np.array([self.names.index(names[i]) for i in self.policy_slots])
        self.mouth_slot = names.index("mouth") if scene in BEAK_SCENES else None
        self.motor_q = np.array([int(self.model.joint(self.qualified(name)).qposadr[0]) for name in self.motor_names])
        self.motor_v = np.array([int(self.model.joint(self.qualified(name)).dofadr[0]) for name in self.motor_names])
        policy_actuators = [self.model.actuator(self.qualified(name)).id for name in self.names]
        joint_ids = self.model.actuator_trnid[policy_actuators, 0]
        if tuple(self.model.joint(joint).name for joint in joint_ids) != tuple(map(self.qualified, self.names)):
            raise ValueError("Giunti e attuatori non corrispondono")
        self.qpos = self.model.jnt_qposadr[joint_ids]
        self.qvel = self.model.jnt_dofadr[joint_ids]
        self.ranges = self.model.jnt_range[joint_ids].copy()
        self.expression_joints = np.array([self.names.index(name) for name in HEAD_JOINTS])
        self.home = upstream.DEFAULT_POSE.astype(np.float64)
        self.trunk = self.model.body(self.qualified("trunk_base")).id
        self.eye = self.model.site(self.qualified("head_camera")).id
        self.gyro = self.data.sensor(self.qualified("imu_ang_vel")).data
        root_joint = self.model.joint(self.qualified("trunk_base_freejoint"))
        self.root_q = int(root_joint.qposadr[0])
        self.root_v = int(root_joint.dofadr[0])
        self.passive_q, self.passive_v = self._passive_addresses()
        self.tof = runtime()[2].Tof(self.model, self.model.site(self.qualified("tof")).id)
        self.robot_bodies = np.array([i for i in range(1, self.model.nbody) if self.model.body_rootid[i] == self.trunk])
        self.robot_geoms = np.flatnonzero(np.isin(self.model.geom_bodyid, self.robot_bodies))
        self.visual_geoms = self.robot_geoms[self.model.geom_group[self.robot_geoms] == 2]
        if not self.shared:
            self.reset()

    def qualified(self, name: str) -> str:
        return name + self.suffix

    def _passive_addresses(self) -> tuple[np.ndarray, np.ndarray]:
        joints = [
            mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_JOINT, self.qualified(f"passive_{name}_backlash"))
            for name in self.names
        ]
        if min(joints) < 0:
            if max(joints) >= 0:
                raise ValueError("Modello con backlash parziale")
            return np.array([], dtype=int), np.array([], dtype=int)
        return self.model.jnt_qposadr[joints], self.model.jnt_dofadr[joints]

    def reset(self) -> None:
        if self.shared:
            raise RuntimeError("Ripristina tutti i paperotti della scena insieme.")
        mj.mj_resetData(self.model, self.data)
        self.data.qpos[self.root_q + 2] = runtime()[0].HOME_TRUNK_Z
        if self.scene_name in NO_FLOOR_SCENES:
            # Keep the original world's named spawn if provided.
            spawn = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_SITE, "duck_spawn")
            if spawn >= 0:
                self.data.qpos[self.root_q:self.root_q+2] = self.model.site_pos[spawn, :2]
        self.data.qpos[self.qpos] = self.home
        if self.home_pose == "250mm":
            if self.spawn_pose is None:
                self.spawn_pose = home_250(self, self.data.qpos)
            self.data.qpos[:] = self.spawn_pose
        if self.scene_name == TERRAIN_SCENE:
            spawn = self.model.site(f"{TERRAIN_PREFIX}partenza_{self.terrain_start}").pos
            self.data.qpos[self.root_q:self.root_q + 3] += spawn
        self.reset_controller()
        mj.mj_forward(self.model, self.data)

    def reset_controller(self) -> None:
        self.bam.reset(self.data.qpos)
        self.bam.last_ts = self.data.time
        spawn_angles = self.data.qpos[self.qpos]
        self.history = deque([spawn_angles.copy() for _ in range(self.delay_ticks + 1)],
                             maxlen=self.delay_ticks + 1)
        self.previous_action = np.zeros_like(self.home, dtype=np.float32)
        self.twist = np.zeros(3)
        self.last_policy_twist = np.zeros(3, dtype=np.float32)
        if self.forward_tracker is not None:
            self.forward_tracker.reset()
            self.maneuver_tracker.reset()
        self.head = np.zeros(4)
        self.mouth_target = 0.0
        self.policy = self.gait
        self.event_started = self.data.time
        self.sitting = False
        self.release_after = None
        self.torque = True
        self.tick_count = 0
        self.last_nudge_n = 0.0
        self.peak_torque = 0.0
        self.positive_work_j = 0.0
        self.negative_work_j = 0.0
        self.tof.random = np.random.default_rng(0)

    def command(self, twist=(0.0, 0.0, 0.0), head=(0.0, 0.0, 0.0, 0.0)) -> None:
        velocity = np.asarray(twist, dtype=float)
        pose = np.asarray(head, dtype=float)
        if velocity.shape != (3,) or pose.shape != (4,) or not np.isfinite(np.r_[velocity, pose]).all():
            raise ValueError("Comando twist/testa fuori contratto")
        forward = 0.6 if self.scene_name == "roller" else 0.3
        self.twist[:] = np.clip(velocity, (-forward, -0.3, -1.5), (forward, 0.3, 1.5))
        if self.forward_tracker is not None and not self.forward_tracker.accepts(self.twist):
            self.forward_tracker.reset()
        if self.maneuver_tracker is not None and not self.maneuver_tracker.accepts(self.twist):
            self.maneuver_tracker.reset()
        caps = np.array([1.1, 1.1, 1.4, 0.31])
        self.head[:] = np.clip(pose, -caps, caps)

    def command_mouth(self, opening: float) -> None:
        if self.mouth_slot is None:
            raise ValueError("Il becco articolato richiede l'ambiente ricostruito.")
        if not np.isfinite(opening):
            raise ValueError("Apertura del becco non finita.")
        self.mouth_target = float(np.interp(opening, [0, 1], MOUTH_RANGE))

    def cut_torque(self) -> None:
        self.torque = False
        self.data.ctrl[self.actuators] = 0
        self.last_policy_twist[:] = 0.0
        if self.forward_tracker is not None:
            self.forward_tracker.reset()
            self.maneuver_tracker.reset()

    def trigger(self, name: str) -> None:
        entry = self.bank.metadata[name]
        if entry.get("mode") == "roller" and self.scene_name != "roller":
            raise ValueError("Questa policy richiede il modello con roller")
        if self.scene_name == "roller" and entry.get("mode") != "roller":
            raise ValueError("Questa policy è stata addestrata per il robot senza roller")
        if self.policy != self.gait and not (self.policy == name == "alpha_sitstand"):
            raise ValueError("Attendere il ritorno alla policy di equilibrio")
        self.bank.session(name)
        self.policy = name
        self.event_started = self.data.time
        self.twist[:] = 0.0
        if name == "alpha_ground_pick" and self.mouth_slot is not None:
            self.mouth_target = float(MOUTH_RANGE[0])
        if self.forward_tracker is not None:
            self.forward_tracker.reset()
            self.maneuver_tracker.reset()
        self.release_after = None
        if entry["kind"] == "scripted":
            self.sitting = not self.sitting
            if not self.sitting:
                self.release_after = entry["ramp_s"] + entry["unwind_s"]
        if name.startswith("ball_kick") and self.scene_name == "palla":
            self._place_ball(name)

    def _place_ball(self, policy: str) -> None:
        source = inference()
        lateral = source.BALL_OFFSET_ABS_Y * (1 if policy.endswith("left") else -1)
        transform = self.data.xmat[self.trunk].reshape(3, 3)[:2, :2]
        joint = self.model.joint("ball_free")
        start = int(joint.qposadr[0])
        velocity = int(joint.dofadr[0])
        self.data.qpos[start:start+2] = self.data.xpos[self.trunk, :2] + transform @ [source.BALL_OFFSET_X, lateral]
        self.data.qpos[start+2] = source.BALL_RADIUS
        self.data.qpos[start+3:start+7] = [1, 0, 0, 0]
        self.data.qvel[velocity:velocity+6] = 0.0
        mj.mj_forward(self.model, self.data)

    def encoded_command(self, *, track_forward: bool = False) -> np.ndarray:
        entry = self.bank.metadata[self.policy]
        age = self.data.time - self.event_started
        duration = self.release_after if self.release_after is not None else entry.get("duration_s")
        if duration is not None and age + 1e-10 >= duration:
            self.policy = self.gait
            self.release_after = None
            entry = self.bank.metadata[self.policy]
        twist = self.twist.copy()
        head = self.head.copy()
        if entry["kind"] == "episodic":
            twist[:] = 0
            head[:] = 0
        encoding = entry.get("command", {})
        if encoding.get("encoding") == "posture_flag":
            twist[:] = [encoding["sit"] if self.sitting else encoding["stand"], 0, 0]
        if encoding.get("encoding") == "phase":
            phase = min(age / encoding["period_s"], encoding["end_phase"])
            twist[:] = [cos(tau * phase), sin(tau * phase), 0.0]
        if track_forward and self.forward_tracker is not None and self.policy == self.gait:
            rotation = self.data.xmat[self.trunk].reshape(3, 3)
            tracker = self.forward_tracker if self.forward_tracker.accepts(twist) else self.maneuver_tracker
            twist = tracker.update(
                twist, self.data.xpos[self.trunk, :2], self.data.qvel[self.root_v:self.root_v+2],
                atan2(rotation[1, 0], rotation[0, 0]), self.gyro[2],
                rotation[2, 2],
            )
        return np.r_[twist, head, np.zeros(6)]

    def encoders(self) -> tuple[np.ndarray, np.ndarray]:
        position = self.data.qpos[self.qpos]
        velocity = self.data.qvel[self.qvel]
        if self.encoder_backlash and self.passive_q.size:
            position += self.data.qpos[self.passive_q]
            velocity += self.data.qvel[self.passive_v]
        return position, velocity

    def observation(self, command: np.ndarray | None = None) -> np.ndarray:
        position, velocity = self.encoders()
        rotation = self.data.xmat[self.trunk].reshape(3, 3)
        return np.concatenate(
            (self.gyro, -rotation[2], position - self.home, velocity, self.previous_action,
             self.encoded_command() if command is None else command), dtype=np.float32,
        )

    def eye_position(self) -> np.ndarray:
        return self.data.site_xpos[self.eye]

    def step(self, *, expression: Expression | None = None, gaze: tuple[float, float] | None = None) -> None:
        if self.shared:
            raise RuntimeError("Avanza tutti i paperotti nello stesso passo fisico.")
        started = self.data.time
        self.prepare_step(expression, gaze)
        for _ in range(SUBSTEPS):
            if self.torque:
                self._update_bam()
            mj.mj_step(self.model, self.data)
            self.record_work()
        mj.mj_forward(self.model, self.data)
        self.finish_step()
        self.check_physics(started)

    def prepare_step(self, expression: Expression | None, gaze: tuple[float, float] | None) -> None:
        self.last_nudge_n = 0.0
        if self.torque:
            command = self.encoded_command(track_forward=True)
            observation = self.observation(command)
            self.previous_action = self.bank.action(self.policy, observation)
            self.last_policy_twist[:] = command[:3]
            scale = self.bank.metadata[self.policy].get("action_scale", 1.0)
            target = np.clip(self.home + self.previous_action * scale, self.ranges[:, 0], self.ranges[:, 1])
            if self.policy != self.gait or self.mouth_slot is None:
                expression = None
            if expression is not None:
                joints = self.expression_joints
                target[joints] = np.clip(target[joints] + expression.head_rad, *self.ranges[joints].T)
            if gaze is not None and self.policy == self.gait:
                joints = self.expression_joints[1:3]
                weight = .55 if expression is not None else 1.
                target[joints] = np.clip(target[joints] + weight * np.asarray(gaze), *self.ranges[joints].T)
            self.history.append(target)
            self.bam.q_target[self.policy_slots] = self.history[0][self.target_order]
            if self.mouth_slot is not None:
                mouth_target = self.mouth_target
                if self.policy == "alpha_ground_pick":
                    period = self.bank.metadata[self.policy]["command"]["period_s"]
                    mouth_target = ground_pick_target((self.data.time - self.event_started) / period)
                elif expression is not None:
                    beak_pose = MOUTH_RANGE[0] + expression.beak_rad_from_closed
                    mouth_target = float(np.clip(mouth_target + expression.beak_blend * (beak_pose - mouth_target),
                                                 *MOUTH_RANGE))
                self.bam.q_target[self.mouth_slot] = mouth_target

    def record_work(self) -> None:
        power = self.data.actuator_force[self.actuators] * self.data.qvel[self.motor_v]
        self.positive_work_j += PHYSICS_DT * float(np.maximum(power, 0).sum())
        self.negative_work_j += PHYSICS_DT * float(np.minimum(power, 0).sum())

    def finish_step(self) -> None:
        self.tick_count += 1
        self.peak_torque = max(self.peak_torque, float(np.max(np.abs(self.data.actuator_force))))

    def check_physics(self, started: float) -> None:
        # MuJoCo adds dt at every substep. Absolute time drifts in a long session
        # even with valid physics, while an unexpected reset changes this tick's advance.
        elapsed = self.data.time - started
        if not np.isfinite(self.data.qpos).all() or not np.isfinite(elapsed) or abs(elapsed - 1 / CONTROL_HZ) > 1e-7:
            self.cut_torque()
            raise FloatingPointError("MuJoCo ha segnalato una perdita di stato o di tempo simulato")

    def _update_bam(self) -> None:
        if not (self.encoder_backlash and self.passive_q.size):
            self.bam.update()
            return
        # Equivalent position-loop error to the mjlab backlash actuator:
        # q_target - (motor + backlash). The MuJoCo state stays untouched.
        original_target = self.bam.q_target.copy()
        self.bam.q_target[self.policy_slots] -= self.data.qpos[self.passive_q][self.target_order]
        try:
            self.bam.update()
        finally:
            self.bam.q_target[:] = original_target

    def nudge(self, force_n: tuple[float, float, float]) -> None:
        force = np.asarray(force_n, dtype=float)
        if force.shape != (3,) or not np.isfinite(force).all():
            raise ValueError("Forza non valida")
        self.data.xfrc_applied[self.trunk, :3] = force
        try:
            self.step()
            self.last_nudge_n = float(np.linalg.norm(force))
        finally:
            self.data.xfrc_applied[self.trunk, :3] = 0.0

    def measure(self) -> dict:
        selected = self.robot_bodies
        mass = self.model.body_mass[selected]
        weighted = np.average(self.data.xipos[selected], axis=0, weights=mass)
        bounds = self.visual_bounds()
        center = self.data.xpos[self.trunk]
        local_com = self.data.xmat[self.trunk].reshape(3, 3).T @ (weighted - center)
        return {
            "mass_kg": float(mass.sum()),
            "aabb_size_m": (bounds[1] - bounds[0]).tolist(),
            "center_of_mass_m": weighted.tolist(),
            "center_of_mass_in_trunk_m": local_com.tolist(),
            "mass_by_body_kg": {self.model.body(i).name: float(m) for i, m in zip(selected, mass)},
            "visual_mesh_instances": len(self.visual_geoms),
            "actuators": list(self.motor_names),
            "passive_backlash_hinges": len(self.passive_q),
        }

    def visual_bounds(self, data=None) -> tuple[np.ndarray, np.ndarray]:
        data = self.data if data is None else data
        low, high = [], []
        for geom in self.visual_geoms:
            mesh = self.model.geom_dataid[geom]
            start = self.model.mesh_vertadr[mesh]
            vertices = self.model.mesh_vert[start:start + self.model.mesh_vertnum[mesh]]
            transform = data.geom_xmat[geom].reshape(3, 3)
            world = vertices @ transform.T + data.geom_xpos[geom]
            low.append(world.min(axis=0))
            high.append(world.max(axis=0))
        return np.min(low, axis=0), np.max(high, axis=0)

    def state(self) -> dict:
        root = self.data.xpos[self.trunk].copy()
        transform = self.data.xmat[self.trunk].reshape(3, 3)
        return {
            "time_s": float(self.data.time),
            "policy": self.policy,
            "requested_twist": self.twist.tolist(),
            "policy_twist": self.last_policy_twist.tolist(),
            "xyz_m": root.tolist(),
            "center_of_mass_m": self.data.subtree_com[self.trunk].tolist(),
            "mouth_tip_height_m": float(self.data.site(self.qualified("mouth_tip")).xpos[2]),
            "velocity_trunk_mps": (transform.T @ self.data.qvel[self.root_v:self.root_v+3]).tolist(),
            "upright": float(transform[2, 2]),
            "yaw_rad": float(np.arctan2(transform[1, 0], transform[0, 0])),
            "joint_rad": self.data.qpos[self.motor_q].tolist(),
            "joint_rad_s": self.data.qvel[self.motor_v].tolist(),
            "torque_nm": self.data.actuator_force[self.actuators].tolist(),
            "positive_mechanical_work_j": self.positive_work_j,
            "negative_mechanical_work_j": self.negative_work_j,
            "contacts": int(self.data.ncon),
        }

    def imu(self) -> dict:
        trunk = {
            "gyro_rad_s": self.gyro.tolist(),
            "acceleration_m_s2": self.data.sensor(self.qualified("imu_accel")).data.tolist(),
        }
        head_site = self.model.site(self.qualified("head_imu")).id
        velocity, acceleration = np.zeros(6), np.zeros(6)
        mj.mj_objectVelocity(self.model, self.data, mj.mjtObj.mjOBJ_SITE, head_site, velocity, 1)
        mj.mj_rnePostConstraint(self.model, self.data)
        mj.mj_objectAcceleration(self.model, self.data, mj.mjtObj.mjOBJ_SITE, head_site, acceleration, 1)
        return {"trunk": trunk, "head": {
            "gyro_rad_s": velocity[:3].tolist(), "acceleration_m_s2": acceleration[3:].tolist(),
        }}
