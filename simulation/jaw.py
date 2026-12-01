"""Reconstruct the lower beak on its published servo mount, as a separate model."""

from pathlib import Path
from xml.etree import ElementTree as XML

import mujoco as mj
import numpy as np


MOUTH_RANGE = np.deg2rad([-5.0, 30.0])
# Published estimate from KeplerC/microduck-with-rss at 80fe5317.
# Use the original meshes for the mass distribution, at this combined mass.
JAW_MASS_KG = 0.015
STL_FACET = np.dtype([("normal", "<f4", (3,)), ("vertices", "<f4", (3, 3)), ("attribute", "<u2")])


def ground_pick_target(phase: float) -> float:
    # Studio coordinates the independent servo around the Pollen policy's lowest reach.
    return float(np.interp(phase, [0.0, 0.15, 0.32, 0.40],
                           [MOUTH_RANGE[0], MOUTH_RANGE[1], MOUTH_RANGE[1], MOUTH_RANGE[0]]))


def _vector(value: str) -> np.ndarray:
    return np.fromstring(value, sep=" ", dtype=float)


def _text(array) -> str:
    return " ".join(f"{value:.12g}" for value in array)


def _shift(center: np.ndarray) -> np.ndarray:
    return np.dot(center, center) * np.eye(3) - np.outer(center, center)


def _inertia(values) -> np.ndarray:
    xx, yy, zz, xy, xz, yz = values
    return np.array([[xx, xy, xz], [xy, yy, yz], [xz, yz, zz]])


def _xml_inertia(inertia: np.ndarray) -> str:
    if np.min(np.linalg.eigvalsh(inertia)) <= 0:
        raise ValueError("Inerzia non positiva dopo la separazione della mandibola")
    return _text([*inertia.diagonal(), inertia[0, 1], inertia[0, 2], inertia[1, 2]])


def stl_volume_moments(path: Path, position: np.ndarray, quaternion: np.ndarray) -> tuple:
    """Signed tetrahedral integrals, in the parent link frame, for a closed STL."""
    data = path.read_bytes()
    facets = np.frombuffer(data, dtype=STL_FACET, offset=84)["vertices"].astype(np.float64)
    if len(facets) != int.from_bytes(data[80:84], "little"):
        raise ValueError(f"STL binario non valido: {path.name}")
    rotation = np.zeros(9)
    mj.mju_quat2Mat(rotation, quaternion)
    facets = facets @ rotation.reshape(3, 3).T + position
    a, b, c = np.moveaxis(facets, 1, 0)
    volumes = np.einsum("ni,ni->n", a, np.cross(b, c)) / 6
    # Check edge connectivity with the raw float32 vertices before trusting the integrals.
    raw = np.frombuffer(data, dtype=STL_FACET, offset=84)["vertices"].reshape(-1, 3)
    _, points = np.unique(raw, axis=0, return_inverse=True)
    triangles = points.reshape(-1, 3)
    edges = np.sort(np.concatenate([triangles[:, [0, 1]], triangles[:, [1, 2]], triangles[:, [2, 0]]]), axis=1)
    if not np.all(np.unique(edges, axis=0, return_counts=True)[1] == 2):
        raise ValueError(f"Mesh aperta: {path.name}")
    volume = float(volumes.sum())
    if volume <= 1e-12:
        raise ValueError(f"Volume orientato non positivo: {path.name}")
    sums = a + b + c
    first = np.einsum("n,ni->i", volumes, sums) / 4
    second = (np.einsum("n,ni,nj->ij", volumes, sums, sums) +
              np.einsum("n,nki,nkj->ij", volumes, facets, facets)) / 20
    return volume, first, second


def model_with_mouth(source: Path) -> bytes:
    tree = XML.parse(source)
    root = tree.getroot()
    head = next(body for body in root.iter("body") if body.get("name") == "jaw_soft")
    # xl330_10 is the head-mounted servo instance in the source MJCF.
    # Its +Y shaft line, through x and z, is independently documented by KeplerC.
    servo = head.find('geom[@mesh="xl330"]')
    hinge = _vector(servo.attrib["pos"]) * [1, 0, 1]
    np.testing.assert_allclose(hinge, [0.003, 0.0, -0.018], rtol=0, atol=1e-8)
    moving = XML.SubElement(head, "body", name="lower_beak", pos=_text(hinge))
    XML.SubElement(moving, "joint", name="mouth", type="hinge", axis="0 1 0",
                   range=_text(MOUTH_RANGE), attrib={"class": "chosen_actuator"})

    volume, first, second = 0.0, np.zeros(3), np.zeros((3, 3))
    for geom in head.findall("geom"):
        mesh = geom.get("mesh")
        if mesh not in {"jaw", "jaw_soft"}:
            continue
        location = _vector(geom.attrib["pos"])
        if geom.get("class") == "visual":
            part = stl_volume_moments(source.parent / "assets" / f"{mesh}.stl",
                                      location, _vector(geom.attrib["quat"]))
            volume += part[0]
            first += part[1]
            second += part[2]
        geom.set("pos", _text(location - hinge))
        head.remove(geom)
        moving.append(geom)

    center = first / volume
    density = JAW_MASS_KG / volume
    jaw_inertia_at_origin = density * (np.trace(second) * np.eye(3) - second)
    jaw_inertia = jaw_inertia_at_origin - JAW_MASS_KG * _shift(center)
    XML.SubElement(moving, "inertial", pos=_text(center - hinge), mass=str(JAW_MASS_KG),
                   fullinertia=_xml_inertia(jaw_inertia))

    combined = head.find("inertial")
    head_mass = float(combined.attrib["mass"])
    combined_center = _vector(combined.attrib["pos"])
    rest_mass = head_mass - JAW_MASS_KG
    rest_center = (head_mass * combined_center - JAW_MASS_KG * center) / rest_mass
    rest_inertia = (_inertia(_vector(combined.attrib["fullinertia"])) + head_mass * _shift(combined_center)
                    - jaw_inertia_at_origin - rest_mass * _shift(rest_center))
    combined.set("pos", _text(rest_center))
    combined.set("mass", str(rest_mass))
    combined.set("fullinertia", _xml_inertia(rest_inertia))
    contacts = root.find("contact")
    if contacts is None:
        contacts = XML.SubElement(root, "contact")
    XML.SubElement(contacts, "exclude", body1="jaw_soft", body2="lower_beak")
    motors = root.find("actuator")
    slot = next(i for i, element in enumerate(motors) if element.get("name") == "head_roll")
    motors.insert(slot + 1, XML.Element("position", name="mouth", joint="mouth",
                                       attrib={"class": "chosen_actuator"}))
    return XML.tostring(root, encoding="utf-8")
