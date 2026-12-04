"""Editable Vita course data and the MuJoCo geometries it describes."""

from dataclasses import dataclass
from enum import StrEnum
import json
from math import atan2, cos, isfinite, radians, sin
from pathlib import Path
from xml.etree import ElementTree

import mujoco as mj
import numpy as np

from models.sources import SCENES


class Kind(StrEnum):
    BALL = "Palla"
    BLOCK = "Ostacolo"
    RAMP = "Rampa"
    STEP = "Soglia"


RADIUS = {Kind.BALL: .035, Kind.BLOCK: .095, Kind.RAMP: .23, Kind.STEP: .14}
RAMP_LENGTH = .42
RAMP_HEIGHT = .024


@dataclass(frozen=True)
class Prop:
    kind: Kind
    x: float
    y: float
    rotation: int = 0

    def __post_init__(self) -> None:
        if not (isfinite(self.x) and isfinite(self.y) and max(abs(self.x), abs(self.y)) <= 100):
            raise ValueError("Coordinate fuori dall’area della scena.")
        if self.rotation not in (0, 90, 180, 270):
            raise ValueError("Usa una rotazione di 0°, 90°, 180° o 270°.")

    @property
    def xy(self) -> np.ndarray:
        return np.array([self.x, self.y])

    @property
    def forward(self) -> np.ndarray:
        angle = radians(self.rotation)
        return np.array([cos(angle), sin(angle)])


def encode(props: tuple[Prop, ...]) -> bytes:
    rows = [{"tipo": p.kind.value, "x": p.x, "y": p.y, "rotazione": p.rotation} for p in props]
    return (json.dumps({"versione": 1, "oggetti": rows}, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def read(path: Path) -> tuple[Prop, ...]:
    if path.stat().st_size > 1_000_000:
        raise ValueError("Il file del percorso è troppo grande.")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("versione") != 1 or not isinstance(data.get("oggetti"), list):
        raise ValueError("Formato del percorso sconosciuto.")
    return tuple(Prop(Kind(row["tipo"]), float(row["x"]), float(row["y"]), row["rotazione"])
                 for row in data["oggetti"])


def box(spec: mj.MjSpec, name: str, prop: Prop, *, along: float, z: float, size,
        color, pitch: float = 0.) -> None:
    x, y = prop.xy + along * prop.forward
    turn = radians(prop.rotation) / 2
    tilt = pitch / 2
    quat = [cos(turn) * cos(tilt), -sin(turn) * sin(tilt), cos(turn) * sin(tilt), sin(turn) * cos(tilt)]
    spec.worldbody.add_geom(name=name, type=mj.mjtGeom.mjGEOM_BOX, pos=[x, y, z], quat=quat,
                            size=size, rgba=color, friction=[.95, .005, .0001])


def attach_props(spec: mj.MjSpec, props: tuple[Prop, ...]) -> None:
    ball_path = SCENES / "ball.xml"
    official = None
    ball_pos = None
    for index, prop in enumerate(props):
        name = f"prop_{index}_"
        match prop.kind:
            case Kind.BALL:
                if official is None:
                    official = mj.MjSpec.from_file(str(ball_path))
                    coordinates = ElementTree.parse(ball_path).getroot().find("worldbody/body").get("pos")
                    ball_pos = tuple(map(float, coordinates.split()))
                frame = spec.worldbody.add_frame(pos=(prop.x - ball_pos[0], prop.y - ball_pos[1], 0))
                frame.attach_body(official.body("ball"), name, "")
            case Kind.BLOCK:
                box(spec, name + "block", prop, along=0, z=.055, size=(.070, .070, .055),
                    color=(.78, .35, .18, 1))
            case Kind.STEP:
                box(spec, name + "step", prop, along=0, z=.0045, size=(.043, .115, .0045),
                    color=(.67, .43, .22, 1))
            case Kind.RAMP:
                tilt = atan2(RAMP_HEIGHT, RAMP_LENGTH / 2)
                half = (RAMP_LENGTH / 4) / cos(tilt)
                for sign, part in ((-1, "up"), (1, "down")):
                    along = sign * (RAMP_LENGTH / 4 - .008 * sin(tilt))
                    box(spec, name + part, prop, along=along, z=RAMP_HEIGHT / 2 - .008 * cos(tilt),
                        size=(half, .145, .008), color=(.24, .61, .48, 1), pitch=sign * tilt)
