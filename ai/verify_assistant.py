"""Verify the shipped assistant with real model inference and logged measurements."""

import argparse
from dataclasses import asdict
from hashlib import file_digest
import json
from pathlib import Path
import platform
from threading import Event
from time import perf_counter

import mujoco as mj
import numpy as np
from PIL import Image

from ai.assistant import AssistDrive, Assistant, normalized, request_for
from ai.dialogue import Dialogue
from ai.memory import Memory
from ai.vision import FACE_THRESHOLD, image_rgb, intersection_over_union
from ai.voice import play, record, wav_duration
from models.assistant_assets import prepare
from simulation.twin import Twin
from simulation.upstream import runtime


def word_errors(reference: str, transcription: str) -> tuple[int, int]:
    words = normalized(reference).split()
    hypothesis = normalized(transcription).split()
    row = list(range(len(hypothesis) + 1))
    for index, word in enumerate(words, 1):
        current = [index]
        for col, observed in enumerate(hypothesis, 1):
            current.append(min(current[-1] + 1, row[col] + 1, row[col - 1] + (word != observed)))
        row = current
    return row[-1], len(words)


def speech_trials(assistant: Assistant, fixtures: Path) -> list[dict]:
    output = []
    for sample in json.loads((fixtures / "speech.json").read_text(encoding="utf-8")):
        filename = fixtures / sample["file"]
        with filename.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != sample["sha256"]:
                raise ValueError(f"Hash del campione vocale non valido: {sample['file']}")
        clock = perf_counter()
        transcript = assistant.voice.transcribe(filename)
        seconds = perf_counter() - clock
        edits, words = word_errors(sample["reference"], transcript.text)
        output.append({**sample, "hypothesis": transcript.text, "edits": edits, "words": words,
                       "audio_duration_s": transcript.duration_s, "inference_wall_s": seconds})
    return output


def vision_trials(assistant: Assistant, fixtures: Path) -> dict:
    vision = assistant.vision
    objects = {}
    for file in ("coco-cats.jpg", "street.jpg"):
        rgb = image_rgb(fixtures / file)
        clock = perf_counter()
        result = vision.detect(rgb)
        objects[file] = {"detections": [asdict(item) for item in result], "wall_s": perf_counter() - clock}
    vectors = []
    for file in ("face-a1.jpg", "face-a2.jpg", "face-b.jpg"):
        faces = vision.face_embeddings(image_rgb(fixtures / file))
        if len(faces) != 1:
            raise ValueError(f"Il campione {file} contiene {len(faces)} volti rilevati")
        vectors.append(faces[0][1])
    assistant.memory.enroll_face("Profilo A", vectors[0])
    enrollment = Memory(assistant.memory.path).faces()["Profilo A"]
    return {"objects": objects, "face_threshold": FACE_THRESHOLD,
            "same_subject": float(enrollment @ vectors[1]), "different_subject": float(enrollment @ vectors[2])}


def drive_trial(command: str) -> dict:
    request = request_for(command, seated=False)
    if request is None or request.action != "move":
        raise ValueError(f"Trascrizione del comando di prova fuori contratto: {command}")
    twin = Twin(home_pose="250mm")
    for _ in range(75):
        twin.step()
    initial = twin.state()
    motor = AssistDrive(twin)
    accepted = motor.start(request)
    expiry = None
    for _ in range(110):
        if motor.tick() == "expired":
            expiry = twin.state()["time_s"] - initial["time_s"]
        twin.step()
    final = twin.state()
    return {"accepted": accepted, "lease_end_sim_s": expiry, "forward_distance_m": final["xyz_m"][0] - initial["xyz_m"][0],
            "final_twist": final["policy_twist"], "upright": final["upright"]}


def camera_trial(assistant: Assistant, out: Path) -> dict:
    twin = Twin("palla")
    camera = runtime()[1].Camera(twin.model, "head_camera")
    try:
        mj.mj_forward(twin.model, twin.data)
        for _ in range(75):
            twin.step()
        camera.renderer.update_scene(twin.data, camera=camera.camera)
        rgb = np.ascontiguousarray(np.rot90(camera.renderer.render(), k=-1))
        detections = assistant.vision.analyze(rgb, {}, ball_scene=True)
        Image.fromarray(rgb).save(out / "camera-palla.png")
        # Simulator object IDs are used only to score the RGB detector.
        camera.renderer.enable_segmentation_rendering()
        truth = np.rot90(camera.renderer.render(), k=-1)
        ball = twin.model.geom("ball_geom").id
        y, x = np.where((truth[:, :, 0] == ball) & (truth[:, :, 1] == mj.mjtObj.mjOBJ_GEOM))
        expected = (int(x.min()), int(y.min()), int(x.max()) + 1, int(y.max()) + 1)
        found = next((item for item in detections if item.label == "palla"), None)
        return {"frame_rgb": list(rgb.shape), "truth_box_px": expected, "found": asdict(found) if found else None,
                "box_iou": intersection_over_union(expected, found.xyxy) if found else 0.0}
    finally:
        camera.renderer.close()


def run(fixtures: Path, out: Path, audio_device: bool) -> dict:
    prepare(verify=True)
    assistant = Assistant(out / "data")
    try:
        speech = speech_trials(assistant, fixtures)
        wer = sum(row["edits"] for row in speech) / sum(row["words"] for row in speech)
        clock = perf_counter()
        wav = assistant.voice.synthesize("Per favore, cammina avanti.")
        rendered = perf_counter() - clock
        (out / "comando.wav").write_bytes(wav)
        transcription = assistant.voice.transcribe(wav)
        drive = drive_trial(transcription.text)
        vision = vision_trials(assistant, fixtures)
        vision["camera_palla"] = camera_trial(assistant, out)
        assistant.memory.save_preference("note", "Il laboratorio si chiama Quercia Blu.")
        clock = perf_counter()
        assistant.dialogue.start()
        startup = perf_counter() - clock
        clock = perf_counter()
        reply = assistant.respond("Come si chiama il laboratorio che ti ho indicato?", "Scena MuJoCo Piano.")
        reply_time = perf_counter() - clock
        backend = assistant.dialogue.backend
        persistent = Memory(assistant.memory.path).recent(2)
        answer_audio = assistant.voice.synthesize(reply.text)
        (out / "risposta.wav").write_bytes(answer_audio)
        devices = None
        if audio_device:
            # Use PortAudio for playback and sample capture. Keep microphone data in memory only.
            captured = record(Event(), max_seconds=0.25)
            devices = {"capture_duration_s": wav_duration(captured), "playback_written_frames": play(answer_audio)}
    finally:
        assistant.close()
    cpu = Dialogue(out / "data" / "llama-cpu.log", gpu=False)
    try:
        clock = perf_counter()
        cpu_reply = cpu.complete([{"role": "user", "content": "Quanto fa due più due? Scrivi solo il numero."}])
        cpu_trial = {**asdict(cpu_reply), "cold_wall_s": perf_counter() - clock, "backend": cpu.backend}
    finally:
        cpu.close()
    gates = {
        "human_audio": len(speech) >= 3 and wer <= 0.18,
        "voice_motion_and_expiry": (drive["accepted"] == "accepted" and drive["lease_end_sim_s"] is not None
                                    and 1.75 <= drive["lease_end_sim_s"] <= 1.85
                                    and drive["forward_distance_m"] > 0.12 and drive["final_twist"] == [0, 0, 0]),
        "two_cats": sum(item["label"] == "cat" and item["score"] > 0.7
                        for item in vision["objects"]["coco-cats.jpg"]["detections"]) == 2,
        "person_and_bus": {"person", "bus"} <= {item["label"] for item in vision["objects"]["street.jpg"]["detections"]},
        "face_enrollment": vision["same_subject"] >= FACE_THRESHOLD > vision["different_subject"],
        "simulated_camera_ball": vision["camera_palla"]["box_iou"] >= 0.80,
        "dialogue_and_persistence": "quercia blu" in normalized(reply.text) and persistent[-1]["content"] == reply.text,
        "cpu_backend": cpu_trial["backend"] == "CPU" and ("4" in cpu_reply.text or "quattro" in normalized(cpu_reply.text)),
    }
    if devices is not None:
        gates["audio_devices"] = devices["capture_duration_s"] > 0.2 and devices["playback_written_frames"] > 10000
    return {
        "python": platform.python_version(), "speech": speech, "sample_word_error_rate": wer,
        "synthesis": {"wav_duration_s": wav_duration(wav), "wall_s": rendered, "transcript": transcription.text,
                      "reply_wav_s": wav_duration(answer_audio)},
        "vision": vision, "simulated_motion": drive,
        "dialogue": {**asdict(reply), "startup_s": startup, "reply_wall_s": reply_time, "backend": backend},
        "cpu": cpu_trial, "audio_devices": devices, "gates": gates,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("runs/assistant"))
    parser.add_argument("--audio-device", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    report = run(args.fixtures, args.out, args.audio_device)
    destination = args.out / "assistant.json"
    destination.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    failed = [name for name, result in report["gates"].items() if not result]
    print(f"WER campioni {report['sample_word_error_rate']:.2%}. Report {destination}")
    if failed:
        raise SystemExit(f"Collaudo assistente fallito: {failed}")
    print(f"Assistente verificato. {len(report['gates'])} prove superate.")


if __name__ == "__main__":
    main()
