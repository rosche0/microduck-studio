# Versi di Vita

I 72 file WAV sono stati generati dalle ricette originali del sintetizzatore Microduck alla revisione indicata qui sotto. Il banco usa tre semi stabili e quattro varianti per ognuna delle sei ricette. I campioni sono PCM a 48 kHz. [Sorgente Microduck di Pollen Robotics](https://github.com/pollen-robotics/microduck/tree/1f24c194a72783e678b92df03f457db601e51544/sounds)

Per rigenerare il banco con Rust 1.92.0, salva i quattro moduli richiesti da `distribution/render_vita_audio.py` dalla cartella `sounds/src` della revisione fissata. Il generatore confronta gli SHA-256 prima di compilare.

```text
python distribution/render_vita_audio.py --rustc /path/to/rustc --source /path/to/sounds/src --out ai/assets/vita/bank.zip
```

Le ricette provengono dal progetto Microduck di Pollen Robotics, distribuito con licenza Apache 2.0. [Licenza del progetto sorgente](https://github.com/pollen-robotics/microduck/blob/1f24c194a72783e678b92df03f457db601e51544/LICENSE)
