"""MJCF geometry and distances for the Studio obstacle course."""

from xml.etree import ElementTree


COURSE_SCENE = "percorso"
FINISH_M = 2.12
LANE_HALF_WIDTH_M = 0.42
OBSTACLES = (
    ("soglia_1", 0.38, 0.006, "0.29 0.76 0.71 1"),
    ("soglia_2", 1.31, 0.008, "0.98 0.64 0.31 1"),
    ("soglia_3", 1.79, 0.009, "0.51 0.66 0.94 1"),
)


def add_course(world: ElementTree.Element) -> None:
    for name, x, height, color in OBSTACLES:
        ElementTree.SubElement(
            world, "geom", name=name, type="capsule", size=str(height),
            fromto=f"{x} {-LANE_HALF_WIDTH_M} 0 {x} {LANE_HALF_WIDTH_M} 0",
            rgba=color, friction="0.9 0.005 0.0001",
        )
    for side in (-1, 1):
        ElementTree.SubElement(
            world, "site", type="box", pos=f"{FINISH_M / 2} {side * (LANE_HALF_WIDTH_M + 0.018)} 0.0015",
            size=f"{FINISH_M / 2 + 0.06} 0.006 0.001", rgba="0.56 0.72 0.83 1",
        )
    for x in (0.0, FINISH_M):
        for i in range(12):
            y = (2 * i + 1) * LANE_HALF_WIDTH_M / 12 - LANE_HALF_WIDTH_M
            ElementTree.SubElement(
                world, "site", type="box", pos=f"{x} {y} 0.0015",
                size=f"0.018 {LANE_HALF_WIDTH_M / 12} 0.001",
                rgba="0.88 0.94 0.98 1" if (i % 2 or x == 0) else "0.09 0.14 0.19 1",
            )
