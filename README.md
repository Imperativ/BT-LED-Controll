# BT-LED-Steuerung

Eine kleine Windows-Steuerung für den gefundenen Controller **IOTBTC54** (NETLED „BT SPI LED CONTROLLER“, in der Hersteller-App als „Regler CC54“). Sie bietet Ein/Aus, Farbwahl, Helligkeit sowie 20 dynamische Szenen mit Geschwindigkeit.

> **Version 2:** Der Controller ist ein *segmentbasierter* IOTBT-Controller (erkennbar an Status `0x56` in seiner Bluetooth-Werbung), nicht die zunächst angenommene ältere IOTBT-Variante. Die Befehle wurden deshalb auf das Segmentprotokoll (`0x3B`, `E1 03`, `E1 01`) umgestellt. Bitte das Startfenster schließen und die aktualisierte `LED-Steuerung-starten.bat` erneut ausführen.

## Starten

1. Den LED-Strip mit Strom versorgen.
2. Die Hersteller-App auf dem Pixel vollständig schließen bzw. deren Verbindung trennen – ein Bluetooth-LE-Controller kann meist nur eine Verbindung gleichzeitig bedienen.
3. Bluetooth am Laptop einschalten.
4. `LED-Steuerung-starten.bat` doppelklicken. Beim ersten Start wird nur die Python-Bibliothek `bleak` installiert.
5. Nach „Controller gefunden“ die Schaltflächen nutzen.

Alternativ in PowerShell:

```powershell
py -3 -m pip install -r requirements.txt
py -3 led_steuerung.py
```

## Hinweise

- Der Controller wurde bei der Einrichtung vom Laptop als `IOTBTC54` unter `08:65:F0:52:CC:54` erkannt. Für eine statische Farbe übergibt die Anwendung denselben Farbwert an alle 20 logischen Strip-Zonen, damit nicht nur die erste Zone leuchtet. Die wechselnde Bluetooth-Adresse ist durch die Suche bei jedem Start berücksichtigt.
- Wenn nichts gefunden wird: Strip kurz vom Strom trennen, innerhalb weniger Meter des Laptops arbeiten und die Handy-App trennen.
- Die Effektbezeichnungen sind vom Controller nicht veröffentlicht; deshalb werden sie neutral als „Effekt 1“ bis „Effekt 12“ angezeigt. Durchprobieren ist gefahrlos.
- Für das Pixel 5 kannst du weiterhin die per QR-Code am Controller verlinkte Hersteller-App Magic Hue verwenden. Diese Desktop-Anwendung ist die unabhängige, grundlegende Laptop-Alternative.
