"""Build and validate FCStd and STEP files with the Python bundled in FreeCAD."""

import argparse
import json
import math
from pathlib import Path

import FreeCAD as App
import Mesh
import Part


ROOT = Path(__file__).resolve().parents[1]


def placement(translation, quat):
    w, x, y, z = quat
    return App.Placement(App.Vector(*translation), App.Rotation(x, y, z, w))


def load_mesh(file: Path):
    mesh = Mesh.Mesh(str(file))
    scale = App.Matrix()
    scale.scale(1000, 1000, 1000)
    mesh.transform(scale)
    return mesh


def create_document(config):
    doc = App.newDocument("MicroduckReference")
    assembly = doc.addObject("App::Part", "MicroduckAlpha")
    assembly.Label = "Microduck · riferimento geometrico Alpha"
    assembly.addProperty("App::PropertyString", "Revision", "Provenienza").Revision = config["revision"]
    assembly.addProperty("App::PropertyString", "MeshLicense", "Provenienza").MeshLicense = config["mesh_license"]
    assembly.addProperty("App::PropertyString", "ModelSource", "Provenienza").ModelSource = config["source"]
    containers = {0: assembly}
    for frame in config["frames"]:
        container = doc.addObject("App::Part", f"Frame{frame['id']}")
        containers[frame["parent"]].addObject(container)
        container.Placement = placement(frame["translation"], frame["orientation_wxyz"])
        container.Label = frame["name"]
        joint = frame["joint"]
        if joint:
            motion = doc.addObject("App::Part", f"Joint{frame['id']}")
            container.addObject(motion)
            motion.Label = joint["name"]
            motion.addProperty("App::PropertyAngle", "Angle", "Cinematica").Angle = joint["home_deg"]
            motion.addProperty("App::PropertyAngle", "MinAngle", "Cinematica").MinAngle = joint["limits_deg"][0]
            motion.addProperty("App::PropertyAngle", "MaxAngle", "Cinematica").MaxAngle = joint["limits_deg"][1]
            pivot = App.Vector(*joint["origin"])
            axis = App.Vector(*joint["axis"])
            if pivot.Length > 1e-8:
                raise ValueError(f"{joint['name']}: asse disassato da parametrizzare")
            # A full rotation at 0 degrees is the identity and loses its axis in FreeCAD.
            # Express the rotation as a whole, with the original axis and editable angle.
            expression = f"rotation(vector({axis.x}; {axis.y}; {axis.z}); max(MinAngle; min(MaxAngle; Angle)))"
            motion.setExpression("Placement", f"placement(vector(0; 0; 0); {expression})")
            container = motion
        containers[frame["id"]] = container
    definitions = {}
    for part in config["parts"]:
        name = part["name"]
        if name not in definitions:
            definitions[name] = load_mesh(ROOT / part["stl"])
        feature = doc.addObject("Mesh::Feature", f"Mesh{part['geom']}")
        containers[part["body"]].addObject(feature)
        feature.Label = name
        feature.Mesh = definitions[name]
        feature.Placement = placement(part["translation"], part["orientation_wxyz"])
        feature.addProperty("App::PropertyString", "SourceSTL", "Provenienza").SourceSTL = part["stl"]
        feature.addProperty("App::PropertyString", "SourceRGBA", "Provenienza").SourceRGBA = str(part["source_color"])
    doc.recompute()
    return doc, definitions


def part_bounds(doc):
    bounds = App.BoundBox()
    for feature in doc.Objects:
        if feature.TypeId != "Mesh::Feature":
            continue
        mesh = feature.Mesh.copy()
        mesh.Placement = App.Placement()
        transform = feature.getGlobalPlacement()
        for point in mesh.Points:
            bounds.add(transform.multVec(point.Vector))
    return [[bounds.XMin, bounds.YMin, bounds.ZMin], [bounds.XMax, bounds.YMax, bounds.ZMax]]


def verify_bounds(config, doc):
    actual = part_bounds(doc)
    error = max(abs(a - b) for first, second in zip(actual, config["bounds_mm"]) for a, b in zip(first, second))
    if error > 0.02:
        raise ValueError(f"Scostamento CAD rispetto a MuJoCo: {error:.6f} mm")
    return {"bounds_mm": actual, "max_abs_difference_mm": error}


def verify_motion(doc):
    motion = next(obj for obj in doc.Objects if obj.Label == "neck_pitch" and hasattr(obj, "Angle"))
    before = motion.Placement.Rotation
    start = float(motion.Angle)
    motion.Angle = start + 5.0
    doc.recompute()
    delta = math.degrees(before.inverted().multiply(motion.Placement.Rotation).Angle)
    if abs(delta - 5) > 1e-4:
        raise ValueError("Il parametro FreeCAD non muove il giunto")
    motion.Angle = start
    doc.recompute()
    return delta


def export_solids(definitions, destination):
    verified = {}
    for name in ("motor_support", "power_support", "banana_pcb_locker", "ankle_left", "ankle_right"):
        mesh = definitions[name]
        if not mesh.isSolid():
            continue
        shell = Part.Shape()
        shell.makeShapeFromMesh(mesh.Topology, 0.01)
        solid = Part.makeSolid(shell).removeSplitter()
        if not solid.isValid() or solid.Volume <= 0 or len(solid.Solids) != 1:
            continue
        step = destination / f"{name}-reference.step"
        solid.exportStep(str(step))
        readback = Part.Shape()
        readback.read(str(step))
        if not readback.isValid() or len(readback.Solids) != 1 or abs(readback.Volume / solid.Volume - 1) > 0.001:
            raise ValueError(f"Round trip STEP non valido per {name}")
        mesh.write(str(destination / f"{name}-reference-mm.stl"))
        verified[name] = {"triangles_source": mesh.CountFacets, "volume_mm3": readback.Volume}
    return verified


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bindings", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--assembly-only", action="store_true")
    args = parser.parse_args()
    config = json.loads(args.bindings.read_text(encoding="utf-8"))
    output = args.destination
    output.mkdir(parents=True, exist_ok=True)
    doc, meshes = create_document(config)
    bounds = verify_bounds(config, doc)
    delta = verify_motion(doc)
    name = "Microduck-Becco-ricostruito.FCStd" if config["scene"] == "becco" else "Microduck-Alpha-riferimento.FCStd"
    if config.get("home_pose") == "250mm":
        name = name.replace(".FCStd", "-HOME250.FCStd")
    fcstd = output / name
    doc.saveAs(str(fcstd))
    App.closeDocument(doc.Name)
    reopened = App.openDocument(str(fcstd))
    reopened.recompute()
    verify_bounds(config, reopened)
    verify_motion(reopened)
    App.closeDocument(reopened.Name)
    result = {**bounds, "neck_command_delta_deg": delta, "visual_parts": len(config["parts"]),
              "unique_meshes": len(meshes), "step_roundtrip": {} if args.assembly_only else export_solids(meshes, output)}
    (output / "verifica-cad.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
