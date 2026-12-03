"""Studio task choices and local training budgets."""

from dataclasses import dataclass
import json

from models.paths import ROOT


VELSTAND_TASK = "Mjlab-VelStand-Flat-Backlash-MicroDuck"
ISAAC_TASK = "IsaacContrib-Velocity-Flat-MicroDuck"
WALK_TASK = "Mjlab-Velocity-Flat-MicroDuck"
STEPS_PER_ENV = 24
BENCHMARK_ENVS = 128


@dataclass(frozen=True)
class Objective:
    key: str
    title: str
    description: str
    reference_iterations: int


OBJECTIVES = {
    VELSTAND_TASK: Objective("velstand", "Camminata ed equilibrio · Pollen",
                            "Allena marcia ed equilibrio da fermo. Con il curriculum impara a reagire alle "
                            "spinte, proteggersi nella caduta e rialzarsi.", 6000),
    ISAAC_TASK: Objective("newton", "Camminata su piano · Isaac Lab e Newton",
                          "Impara appoggi, direzione e velocità sul piano tramite la fisica Newton. "
                          "Il trasferimento al gemello MuJoCo si misura separatamente.", 50000),
    WALK_TASK: Objective("walk", "Camminata su piano · Pollen",
                         "Segue comandi avanti, laterali e di rotazione. Riceve ricompense per "
                         "il movimento richiesto, la postura e gli appoggi.", 50000),
    "Mjlab-StandUp-Flat-MicroDuck": Objective("standup", "Rialzata da terra",
                                              "Impara a tornare in piedi da seduto e da terra. La progressione "
                                              "include partenze sulla pancia e sulla schiena.", 15000),
    "Mjlab-SitStand-Flat-MicroDuck": Objective("sitstand", "Seduta e rialzata",
                                               "Impara a sedersi e tornare in piedi a comando, con transizioni "
                                               "morbide. Si esercita partendo da posture controllate.", 15000),
    "Mjlab-GroundPick-Flat-MicroDuck": Objective("groundpick", "Gesto di presa a terra",
                                                 "Abbassa il corpo e la punta del becco, poi torna in piedi. "
                                                 "La presa con la mandibola e il sollevamento dell’oggetto "
                                                 "si provano in Simula.", 20000),
}


def throughput_benchmark() -> dict:
    path = ROOT / "documentation" / "evidence" / "addestramento-rtx4050.json"
    return json.loads(path.read_text(encoding="utf-8"))["tasks"]


def duration_text(seconds: float) -> str:
    minutes = max(1, round(seconds / 60))
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours} h {minutes:02d} min"
    return f"{minutes} min"
