# Interfaccia dell'assistente

Il simulatore possiede un confine applicativo reale. I controlli pubblici `Twin.command` accettano velocità e posa della testa in unità fisiche, `Twin.trigger` avvia una policy e `Twin.command_mouth` accetta una frazione di apertura nel modello ricostruito. Sulla macchina fisica la controparte è la superficie di intenti Pollen in `robotd`, che esercita limiti, scadenze e supervisione.

`IntentGate` implementa il primo adattatore per l'assistente. Accetta `move`, `look`, `sit_stand` e `stop` con scadenza massima di 500 ms. Valida la forma del comando, applica il blocco se il robot perde postura e lascia il limite di velocità al controller. I test usano MuJoCo per verificare la scadenza e una posa di caduta. L'adattatore è utilizzabile nel loop in simulazione prima di ogni step.

La pipeline di comando, la politica di equilibrio e l'arresto appartengono al controller. La configurazione dei servizi domotici e della memoria e i modelli vocali e visivi vanno verificati in una milestone dedicata.

[Intenti ufficiali e autonomia del Microduck](https://github.com/pollen-robotics/microduck/blob/1f24c194a72783e678b92df03f457db601e51544/docs/design/autonomous.md)
