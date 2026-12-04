# Costruire il setup Windows

Servono Windows x64, un checkout Git pulito, il compilatore Inno Setup e le DLL x64 della redistribuzione MSVC VC143. La build verificata usa Inno Setup 6.7.3. [Compilazione dalla riga di comando](https://jrsoftware.org/inno-setup/documentation/topic_compilercmdline.htm) · [Distribuzione side-by-side del runtime C++](https://learn.microsoft.com/en-us/cpp/windows/deployment-in-visual-cpp?view=msvc-180)

Popola `.sources` con `python -m models.sources` e `python -m models.assistant_assets`. Usa una copia di CPython portabile 3.12.16 x64. Installa le dipendenze in `Lib\site-packages` nella copia, così il pacchetto può avviarsi indipendentemente da Python sul sistema.

```powershell
uv pip sync --target "$runtime\Lib\site-packages" --link-mode copy --python "$runtime\python.exe" requirements-win.lock.txt requirements-ai-win.lock.txt
& "$runtime\python.exe" -m distribution.build_windows --iscc $iscc --runtime $runtime --sources '.sources' --crt $crt --out 'runs/distribution'
```

`$runtime` indica la cartella di CPython, `$iscc` il file `ISCC.exe` e `$crt` la cartella `x64\Microsoft.VC143.CRT` del redistributable. Il builder verifica i checksum degli asset e dei modelli, le versioni Python e delle dipendenze e la revisione BAM. Prepara gli XML per Becco, Appartamento e Palla prima di compilare il setup. Scrive l'eseguibile, il suo SHA-256 e `build-info.json` con l’identificativo del commit e del runtime.

Dopo la compilazione, prova installazione da menu Start, riapertura, rapporto salvato, riparazione e disinstallazione con un profilo di test. `MICRODUCK_PROFILE_DIR` permette di isolare i dati durante le prove. La cartella dati usuale resta separata dai file riscritti dal setup.

Per una versione con gli stessi asset e lo stesso runtime, puoi preparare un aggiornamento leggero della copia già installata. Il setup usa la voce esistente nel menu Start e verifica la versione di partenza.

```powershell
& "$runtime\python.exe" -m distribution.build_windows_update --iscc $iscc --out 'runs/distribution/update'
```
