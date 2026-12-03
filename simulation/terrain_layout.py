"""Three adjacent routes composed from colliding MuJoCo geoms."""

from math import atan2, cos, hypot, sin
from xml.etree import ElementTree


TERRAIN_SCENE = "terreno"
TERRAIN_PREFIX = "terreno_"
STAIR_RISE_M = 0.012
STAIR_TREAD_M = 0.16
STAIR_COUNT = 4
PLATFORM_M = STAIR_RISE_M * STAIR_COUNT
BEGIN_M, LANDING_M, END_M = .58, 1.49, 1.98
ICE_FRICTION = .28
ICE_TOP_M = .004
LANE_Y_M = .54
HALF_WIDTH_M = .21
STARTS = {
    "ingresso": (0.0, 0.0, 0.0),
    "scale": (.20, LANE_Y_M, 0.0),
    "rampe": (.20, -LANE_Y_M, 0.0),
    "scivoloso": (.18, 0.0, 0.0),
}
LABELS = {"ingresso": "Ingresso", "scale": "Scale", "rampe": "Rampe", "scivoloso": "Pavimento scivoloso"}

AMBER = ".65 .38 .19 1"
AMBER_LINE = ".95 .76 .51 1"
TEAL = ".15 .46 .39 1"
TEAL_LINE = ".58 .86 .76 1"
ICE = ".20 .53 .73 1"
ICE_LINE = ".69 .88 .96 1"


def xyz(values) -> str:
    return " ".join(f"{value:.8g}" for value in values)


def box(world, name, begin, end, y, top, color, *, base=0.0, friction=.90, priority=0) -> None:
    ElementTree.SubElement(world, "geom", name=f"{TERRAIN_PREFIX}{name}", type="box", rgba=color,
                           pos=xyz(((begin + end) / 2, y, (top + base) / 2)),
                           size=xyz(((end - begin) / 2, HALF_WIDTH_M, (top - base) / 2)),
                           friction=xyz((friction, .005, .0001)), priority=str(priority))


def ramp(world, name, begin, end, y, low, high, color) -> None:
    angle = atan2(high - low, end - begin)
    thick = .012
    ElementTree.SubElement(
        world, "geom", name=f"{TERRAIN_PREFIX}{name}", type="box", rgba=color, friction=".9 .005 .0001",
        pos=xyz(((begin + end) / 2 + thick * sin(angle), y, (low + high) / 2 - thick * cos(angle))),
        size=xyz((hypot(end - begin, high - low) / 2, HALF_WIDTH_M, thick)),
        quat=xyz((cos(angle / 2), 0, -sin(angle / 2), 0)),
    )


def stripe(world, x, y, z, color, *, half_x=.005, half_y=HALF_WIDTH_M - .018) -> None:
    ElementTree.SubElement(world, "site", type="box", pos=xyz((x, y, z + .0013)),
                           size=xyz((half_x, half_y, .00035)), rgba=color)


def add_terrain(world: ElementTree.Element) -> None:
    for name, pos in STARTS.items():
        ElementTree.SubElement(world, "site", name=f"{TERRAIN_PREFIX}partenza_{name}", type="sphere",
                               pos=xyz(pos), size=".002", rgba="0 0 0 0")
    platform_start = BEGIN_M + STAIR_TREAD_M * STAIR_COUNT
    for i in range(STAIR_COUNT):
        x = BEGIN_M + i * STAIR_TREAD_M
        top = (i + 1) * STAIR_RISE_M
        box(world, f"gradino_{i + 1}", x, x + STAIR_TREAD_M, LANE_Y_M, top, AMBER)
        stripe(world, x + .012, LANE_Y_M, top, AMBER_LINE)
    ramp(world, "rampa_salita", BEGIN_M, platform_start, -LANE_Y_M, 0.0, PLATFORM_M, TEAL)
    for name, y, color in (("scale", LANE_Y_M, AMBER), ("rampe", -LANE_Y_M, TEAL)):
        box(world, f"pedana_{name}", platform_start, LANDING_M, y, PLATFORM_M, color)
        ramp(world, f"rampa_discesa_{name}", LANDING_M, END_M, y, PLATFORM_M, 0.0, color)
    stripe(world, platform_start + .02, -LANE_Y_M, PLATFORM_M, TEAL_LINE)

    box(world, "ghiaccio", .41, 1.70, 0.0, ICE_TOP_M, ICE, base=-.02, friction=ICE_FRICTION, priority=2)
    for x in (.46, .71, .96, 1.21, 1.46, 1.65):
        stripe(world, x, 0.0, ICE_TOP_M, ICE_LINE, half_x=.007)
    for y, color in ((LANE_Y_M, AMBER_LINE), (0.0, ICE_LINE), (-LANE_Y_M, TEAL_LINE)):
        for x in (.11, .26, END_M + .08):
            stripe(world, x, y, 0.0, color, half_x=.017, half_y=.035)
