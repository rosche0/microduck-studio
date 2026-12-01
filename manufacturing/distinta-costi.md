# Distinta costi del prototipo

Prezzi unitari di listino pubblicati e consultati il **1 dicembre 2026**, in EUR. Il totale usa l'IVA esposta da ciascun fornitore e lascia fuori trasporto, lavorazioni e voci senza prezzo. Il listino non garantisce la disponibilità delle quantità richieste. [Distinta CSV](bom-costs.csv)

| Gruppo | Quantità | Costo unitario | Subtotale | Fonte |
|---|---:|---:|---:|---|
| ROBOTIS DYNAMIXEL XL330-M288-T | 15 | 41,95 € | 629,25 € | [MYBOTSHOP](https://www.mybotshop.de/DYNAMIXEL-XL330-M288-T_1) |
| Radxa ZERO 3W 2 GB senza eMMC e senza pin | 1 | 69,50 € | 69,50 € | [Neven7](https://www.neven7.eu/p/radxa-zero-3w) |
| SanDisk High Endurance microSDHC 32 GB | 1 | 26,90 € | 26,90 € | [BerryBase](https://www.berrybase.de/en/sandisk-high-endurance-microsdhc-uhs-i-u3-memory-card-adapter-32gb) |
| SparkFun Micro LSM6DSV16X | 2 | 26,20 € | 52,40 € | [BerryBase](https://www.berrybase.de/sparkfun-qwiic-micro-6dof-imu-breakout-lsm6dsv16x) |
| SparkFun VL53L5CX | 1 | 34,90 € | 34,90 € | [BerryBase](https://www.berrybase.de/en/sparkfun-qwiic-tof-imager-vl53l5cx) |
| Camera Pi 2 IMX219 | 1 | 16,90 € | 16,90 € | [BerryBase](https://www.berrybase.de/raspberry-pi-camera-module-8mp-v2?p=1) |
| Modulo PN532 | 2 | 7,00 € | 14,00 € | [BerryBase](https://www.berrybase.de/pn532-nfc-und-rfid-modul-inkl.-karte-dongle) |
| Microfono PDM Adafruit ADA3492 | 1 | 5,45 € | 5,45 € | [BerryBase](https://www.berrybase.de/adafruit-pdm-mems-mikrofon-breakout) |
| Amplificatore SparkFun MAX98357A | 1 | 7,60 € | 7,60 € | [BerryBase](https://www.berrybase.de/sparkfun-i2s-audio-breakout-max98357a) |
| Altoparlante Adafruit ADA3351 | 1 | 5,50 € | 5,50 € | [BerryBase](https://www.berrybase.de/mono-gehaeuselautsprecher-3w-4-ohm) |
| Batteria CELLONIC NP-F550 2600 mAh | 1 | 21,95 € | 21,95 € | [Subtel](https://www.subtel.be/en/1x-sony-np-f550-battery-2600mah-from-cellonic-o.html) |
| Elegoo Rapid PETG 1 kg | 1 | 14,29 € | 14,29 € | [3DJake Italia](https://www.3djake.it/elegoo/rapid-petg-black) |
| Elegoo TPU 95A 1 kg | 1 | 18,29 € | 18,29 € | [3DJake Italia](https://www.3djake.it/elegoo/tpu-95a-black-4) |
| **Subtotale di 13 voci** | | | **916,93 €** | |

Il preventivo assume quindici M288-T della famiglia XL330, due breakout IMU, una scheda di sviluppo RK3566 e materiali per prove di stampa. Il Radxa della variante quotata risultava senza stock. Restano da identificare il suffisso dei servo di produzione, la variante elettronica, la catena audio e le tolleranze di montaggio. La distinta di origine conserva le caratteristiche dichiarate, compresi 1 GB di RAM e 32 GB di memoria per il prodotto. [Specifica e press kit Pollen](https://pollen-robotics.com/microduck/press-kit/) · [Dati costruttivi Radxa](https://radxa.com/products/zeros/zero3w/) · [Distinta di riferimento](../electronics/bom-reference.csv)

Restano **6 voci senza prezzo** nella stima prototipo. Sono PCB commerciale e assemblaggio, bridge IMU, alimentazione e protezioni, cablaggi, ferramenta e leveraggi, stampa e montaggio. L'interfaccia di banco **U2D2 è quotata 55,95 €** a parte. [MYBOTSHOP U2D2](https://www.mybotshop.de/ROBOTIS-DYNAMIXEL-U2D2_1)

In Robotics Studio apri **Componenti** per cercare le voci, vedere le note di provenienza, aprire la fonte e salvare il CSV. `python -m manufacturing.bom` ricalcola il subtotale in decimali e conserva l'elenco delle righe aperte.

Il [preventivo standard aggiornato](preventivo-standard.md) riporta i listini dello stesso assortimento e il prezzo di un secondo fornitore per i Dynamixel.
