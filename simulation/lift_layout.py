"""MuJoCo fixture for a free object held between the Pollen beak surfaces."""

from xml.etree import ElementTree as XML


LIFT_SCENE = "sollevamento"
SUPPORT_HEIGHT_M = 0.161
OBJECT_RADIUS_M = 0.004
OBJECT_HALF_SHAFT_M = 0.059
OBJECT_MASS_KG = 0.008
OBJECT_GEOM = "lift_rod"
OBJECT_JOINT = "lift_rod_free"
SUPPORTS = ("lift_support_left", "lift_support_right")
PADS = ("lift_beak_top", "lift_beak_bottom")


def name_contact_surfaces(body: bytes) -> bytes:
    root = XML.fromstring(body)
    for name, mesh in zip(PADS, ("soft_mouth_top", "jaw_soft"), strict=True):
        root.find(f'.//geom[@mesh="{mesh}"]').set("name", name)
    return XML.tostring(root, encoding="utf-8")


def add_lift_fixture(scene: XML.Element) -> None:
    world = scene.find("worldbody")
    half_height = SUPPORT_HEIGHT_M / 2
    for name, side in zip(SUPPORTS, (-1, 1), strict=True):
        XML.SubElement(world, "geom", name=name, type="box", pos=f"0.063 {side * 0.056} {half_height}",
                       size=f"0.016 0.007 {half_height}", rgba="0.14 0.32 0.37 1")
    rod = XML.SubElement(world, "body", name="lift_object", pos=f"0.063 0 {SUPPORT_HEIGHT_M + OBJECT_RADIUS_M + 0.0001}")
    XML.SubElement(rod, "freejoint", name=OBJECT_JOINT)
    XML.SubElement(rod, "geom", name=OBJECT_GEOM, type="capsule",
                   fromto=f"0 {-OBJECT_HALF_SHAFT_M} 0 0 {OBJECT_HALF_SHAFT_M} 0",
                   size=str(OBJECT_RADIUS_M), mass=str(OBJECT_MASS_KG), rgba="0.31 0.95 0.47 1",
                   contype="4", conaffinity="0")
    contacts = XML.SubElement(scene, "contact")
    for support in (*SUPPORTS, "floor"):
        XML.SubElement(contacts, "pair", geom1=support, geom2=OBJECT_GEOM, condim="4",
                       friction="1 1 .01 .001 .001")
    for pad in PADS:
        # Task-specific contact with the two soft STL surfaces, including rolling friction.
        XML.SubElement(contacts, "pair", geom1=pad, geom2=OBJECT_GEOM, condim="6",
                       friction="1.3 1.3 .015 .003 .003", solref=".012 1", solimp=".9 .95 .001")
