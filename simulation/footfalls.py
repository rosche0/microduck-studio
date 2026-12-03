"""Measure fresh footfalls from the load on each foot collision geom."""

import mujoco as mj
import numpy as np


MIN_NORMAL_FORCE_N = 0.04
MIN_SWING_TICKS = 3


class Footfalls:
    def __init__(self, model: mj.MjModel, surfaces=()) -> None:
        self.floor = model.geom("floor").id
        self.surfaces = {self.floor, *surfaces}
        self.feet = {model.geom(f"{side}_foot_collision").id: side for side in ("left", "right")}
        self.airborne = {"left": 0, "right": 0}
        self.events: list[tuple[int, str]] = []
        self.wrench = np.zeros(6)
        self.surface_loads: dict[int, float] = {}

    def sample(self, model: mj.MjModel, data: mj.MjData, tick: int) -> float:
        loads = {"left": 0.0, "right": 0.0}
        self.surface_loads.clear()
        for contact_id in range(data.ncon):
            contact = data.contact[contact_id]
            geom1, geom2 = contact.geom
            surface, foot = (geom1, geom2) if geom1 in self.surfaces else (geom2, geom1)
            side = self.feet.get(foot) if surface in self.surfaces else None
            if side is not None and contact.efc_address >= 0:
                mj.mj_contactForce(model, data, contact_id, self.wrench)
                load = float(self.wrench[0])
                loads[side] += load
                if surface != self.floor:
                    self.surface_loads[surface] = self.surface_loads.get(surface, 0.0) + load
        for side, force in loads.items():
            if force < MIN_NORMAL_FORCE_N:
                self.airborne[side] += 1
                continue
            if self.airborne[side] >= MIN_SWING_TICKS:
                self.events.append((tick, side))
            self.airborne[side] = 0
        return sum(loads.values())


def alternating_touchdowns(events: list[tuple[int, str]]) -> int:
    return sum(prev_tick != tick and prev != side
               for (prev_tick, prev), (tick, side) in zip(events, events[1:]))
