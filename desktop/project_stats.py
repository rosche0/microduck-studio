"""Project figures shared by the Studio dashboard and the PDF."""

from dataclasses import dataclass
from datetime import datetime
import json
from math import acos, degrees
from pathlib import Path
from statistics import median

from PySide6.QtGui import QImage

from desktop.version import VERSION
from manufacturing import bom
from models.paths import ROOT, RUNS
from simulation.policies import CONTROL_HZ
from simulation.twin import PHYSICS_DT
from training.profiles import OBJECTIVES


EVIDENCE = ROOT / "documentation" / "evidence"


def number(value, decimals: int = 0) -> str:
    return f"{value:,.{decimals}f}".translate(str.maketrans(",.", ".,"))


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


@dataclass(frozen=True)
class Section:
    title: str
    source: str
    rows: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Snapshot:
    captured: str
    version: str
    scene: str
    image: QImage
    badges: tuple[tuple[str, str], ...]
    live: tuple[Section, ...]
    trials: tuple[Section, ...]
    engineering: tuple[Section, ...]
    joints: tuple[tuple[str, str, str, str], ...]


def training_latest() -> Section:
    folder = RUNS / "training-ui"
    files = sorted(folder.glob("session-*.json"), key=lambda path: path.name, reverse=True)
    for path in files:
        try:
            row = read_json(path)
            iterations = row["iterations"]
            task = row["task"]
            values = [entry["steps_per_second"] for entry in iterations if entry.get("steps_per_second", 0) > 0]
            state = {"completed": "Completata", "stopped": "Fermata al salvataggio", "error": "Terminata con errore"}
            rows = [
                ("Obiettivo", OBJECTIVES[task].title if task in OBJECTIVES else task),
                ("Stato", state.get(row["state"], row["state"])),
                ("GPU", row.get("gpu") or "GPU non rilevata dal registro"),
                ("Ambienti e aggiornamenti", f"{number(row['environments'])} / {number(len(iterations))}"),
                ("Passi PPO", number(iterations[-1]["steps"]) if iterations else "Nessun aggiornamento registrato"),
            ]
            if values:
                rows.append(("Rendimento mediano", f"{number(median(values))} passi/s"))
            if row.get("last_checkpoint"):
                rows.append(("Checkpoint registrato", row["last_checkpoint"]))
            stamp = datetime.fromtimestamp(path.stat().st_mtime).astimezone().strftime("%d/%m/%Y · %H:%M")
        except (OSError, KeyError, TypeError, ValueError, IndexError):
            continue
        return Section("Ultima sessione di Addestra", f"Registro del profilo · {stamp}", tuple(rows))
    return Section("Ultima sessione di Addestra", "Registro del profilo", (
        ("Cronologia", "Nessuna sessione salvata in questo profilo."),
    ))


def trial_sections() -> tuple[Section, ...]:
    walk = read_json(EVIDENCE / "gait-tracking.json")["trials"]["studio_beak"]
    push = read_json(EVIDENCE / "spinta-laterale.json")["scenes"]["becco"]["push"]
    stand = read_json(EVIDENCE / "rialzata.json")["scenes"]["becco"]["trial"]
    lift = read_json(EVIDENCE / "presa-sollevamento.json")["closed_beak"]
    course = read_json(EVIDENCE / "obstacle-course.json")["independent_seeds"]
    mood_check = read_json(EVIDENCE / "studio-013-motions.json")
    moods = mood_check["measurements"]
    blocks = [
        Section("Marcia, equilibrio e presa", "Collaudi ripetibili in MuJoCo", (
            *((
                f"Marcia a {number(entry['target_mps'], 2)} m/s",
                f"{number(entry['forward_speed_mps'], 3)} m/s · {number(sum(entry['touchdowns'].values()))} appoggi",
            ) for entry in walk),
            ("Spinta laterale", f"{number(push['impulse_ns'], 3)} N·s · recupero in {number(push['recovery_after_pulse_s'], 2)} s"),
            ("Rialzata", f"{number(stand['rise_s'], 2)} s · {number(stand['walked_m'], 3)} m dopo la ripartenza"),
            ("Percorso con ostacoli",
             f"{course['studio_closed_beak_successes']}/{course['total']} semi indipendenti conclusi"),
            ("Presa con sollevamento",
             f"{number(1000 * lift['final_clearance_m'], 2)} mm · {number(lift['held_s'], 2)} s di tenuta"),
        )),
        Section("Emozioni", f"Escursioni misurate sul gemello · Studio {mood_check['studio']}", (
            *((
                name,
                f"Testa {number(data['head_max_deg_relative_to_trunk'], 1)}° · becco {number(data['joint_spans_deg']['mouth'], 1)}°",
            ) for name, data in moods["gestures"].items()),
            ("Inattività", f"{number(moods['events']['idle_s'])} s simulati prima di Annoiato"),
        )),
    ]
    terrain_file = EVIDENCE / "terreno-studio.json"
    if terrain_file.is_file():
        terrain = read_json(terrain_file)["routes"]
        rows = [(
            name.title(),
            f"{number(data['distance_m'], 2)} m in {number(data['elapsed_sim_s'], 2)} s",
        ) for name, data in terrain.items()]
        ice = terrain["scivoloso"]["foot_contact_mu"]
        rows.append(("Attrito di contatto", f"{number(ice['terreno_ghiaccio'][0], 2)} sul ghiaccio · "
                                             f"{number(ice['floor'][0], 2)} sul piano"))
        blocks.append(Section("Terreno", "Tre attraversamenti con lo stesso comando di marcia", tuple(rows)))
    return tuple(blocks)


def engineering_sections() -> tuple[Section, ...]:
    benchmark = read_json(EVIDENCE / "addestramento-rtx4050.json")
    release = read_json(EVIDENCE / "addestra-diretta.json")["installed_windows"]
    costs = bom.load()
    prototype, bench = (bom.estimate(costs, scope) for scope in ("prototipo", "banco"))
    quote_date = max(part.checked for part in costs if part.unit_eur is not None)
    return (
        Section("Rendimento CUDA", f"{benchmark['gpu']} · {benchmark['environments']} ambienti per obiettivo", tuple(
            (
                objective.title,
                f"{number(benchmark['tasks'][objective.key]['median_steps_s'])} passi/s",
            )
            for objective in OBJECTIVES.values() if objective.key in benchmark["tasks"]
        )),
        Section("Collaudo della diretta", "Riferimento misurato nel pacchetto Studio 0.8.0", tuple(
            (
                title, f"{number(engine['ppo_steps'])} passi · "
                       f"{number(engine['median_steps_s_128_grid'])} passi/s con la griglia completa",
            )
            for title, engine in (("Pollen mjlab", release["cuda"]["pollen"]),
                                  ("Isaac Lab Newton", release["cuda"]["newton"]))
        )),
        Section("Distinta componenti", f"Rilevazione retail salvata il {quote_date}", (
            ("Prototipo · voci quotate", bom.money(prototype["subtotal_eur"])),
            ("Prototipo · completezza", f"{prototype['priced_lines']} quotazioni · "
                                         f"{len(prototype['open_lines'])} voci da quotare"),
            ("Banco prova · voci quotate", bom.money(bench["subtotal_eur"])),
            ("Banco prova · completezza", f"{bench['priced_lines']} quotazione · "
                                           f"{len(bench['open_lines'])} voci da quotare"),
        )),
    )


def collect(twin, home: dict, *, scene: str, renderer: str, emotion: str, image: QImage) -> Snapshot:
    state = twin.state()
    now = datetime.now().astimezone().isoformat(sep=" ", timespec="seconds")
    width, length, height = (1000 * value for value in home["aabb_size_m"])
    motion = state["velocity_trunk_mps"]
    desired = state["requested_twist"]
    tilt = degrees(acos(max(-1, min(1, state["upright"]))))
    mesh_count = len(twin.visual_geoms)
    badges = (("Altezza HOME", f"{number(height, 3)} mm"),
              ("Massa simulata", f"{number(home['mass_kg'] * 1000, 1)} g"),
              ("Attuatori", str(len(twin.motor_names))),
              ("Controllo", f"{CONTROL_HZ} Hz"))
    live = (
        Section("Modello e sensori", "Misure della scena caricata", (
            ("Ambiente", scene),
            ("Ingombro HOME X / Y / Z", f"{number(width, 1)} / {number(length, 1)} / {number(height, 1)} mm"),
            ("Mesh e giunti passivi", f"{mesh_count} mesh · {len(twin.passive_q)} giunti con gioco"),
            ("Sensori simulati", "Camera · ToF 8 × 8 · due IMU"),
            ("Passo fisico", f"{number(PHYSICS_DT * 1000, 0)} ms"),
            ("Alimentazione virtuale", f"{number(twin.voltage, 2)} V · ritardo {twin.delay_ticks} cicli"),
        )),
        Section("Stato del gemello", "Istantanea al momento del rilevamento", (
            ("Tempo e rete di controllo", f"{number(state['time_s'], 2)} s · {state['policy']}"),
            ("Avanti richiesti / misurati", f"{number(desired[0], 3)} / {number(motion[0], 3)} m/s"),
            ("Laterale misurata", f"{number(motion[1], 3)} m/s"),
            ("Quota del tronco / inclinazione", f"{number(1000 * state['xyz_m'][2], 1)} mm / {number(tilt, 1)}°"),
            ("Contatti attivi", str(state["contacts"])),
            ("Lavoro meccanico positivo", f"{number(state['positive_mechanical_work_j'], 2)} J"),
            ("Picco di coppia della sessione", f"{number(twin.peak_torque, 3)} N·m"),
            ("Emozione", emotion),
            ("Scheda grafica", renderer),
        )),
    )
    joints = tuple(
        (name, number(degrees(position), 1), number(degrees(speed), 1), number(torque, 3))
        for name, position, speed, torque in zip(
            twin.motor_names, state["joint_rad"], state["joint_rad_s"], state["torque_nm"], strict=True
        )
    )
    return Snapshot(now, VERSION, scene, image, badges, live, trial_sections(),
                    (training_latest(), *engineering_sections()), joints)
