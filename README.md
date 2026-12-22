# ATTACK Heat Pump: neoficiální integrace pro Home Assistant

> **⚠️ Neoficiální integrace.** Projekt nevytvořila, neschválila ani nepodporuje
> společnost ATTACK. S dotazy k integraci se neobracejte na výrobce ani na jeho
> servis. Název ATTACK je zde použit jen k označení zařízení, se kterými
> integrace pracuje, a patří svému vlastníkovi.

Místní integrace tepelných čerpadel ATTACK. Panel čerpadla se připojuje přímo
k Home Assistantu, bez ESP a bez dalšího počítače.

*English: unofficial local integration for ATTACK heat pumps, not affiliated with
or supported by the manufacturer. The panel's TCP
connection to `heatpump.attack.sk:18899` is redirected to Home Assistant, which
decodes it and optionally passes it on. See [docs/PROTOCOL.md](docs/PROTOCOL.md).*

> **Stav: zkušební verze.** Protokol byl zjištěn z provozu jediného čerpadla.
> Použití je na vlastní riziko.

## Co umí

**Čtení:** stav a režim, teploty (výstup, zpátečka, teplá voda, topná voda,
pokoj, venek, chladivo), příkon, spotřeba topení a ohřevu vody, kompresor,
ventilátor, tlaky, čerpadlo, ventil, oba topné okruhy a jejich křivky.

**Ovládání** (ve výchozím stavu vypnuté):

| Co | Rozsah | Ověřeno na čerpadle |
|---|---|---|
| Režim: topení / teplá voda / obojí | | ano |
| Teplá voda | 35–50 °C | ano |
| Okruh 1: pevná teplota | 25–45 °C | ano |
| Okruh 1: ekvitermní regulace zap/vyp | | ano |
| Okruh 1: 5 bodů křivky | 20–55 °C | bod 4 ano, ostatní odvozené |
| Okruh 2: zapnutí | | ano |
| Okruh 2: pevná teplota | 25–45 °C | jen částečně |
| Okruh 2: ekvitermní regulace zap/vyp | | ne, odvozené podle okruhu 1 |
| Okruh 2: 5 bodů křivky | 20–55 °C | ne, odvozené podle okruhu 1 |

Venkovní teplota, ke které bod křivky patří, je v atributu `outdoor_temperature`.
Než poprvé změníte neověřenou hodnotu, porovnejte ji s panelem čerpadla.
Pozor na nejvyšší přípustnou teplotu podlahového topení.

## Instalace

1. HACS → Vlastní repozitáře → přidat adresu tohoto repozitáře jako *Integrace*.
   Nebo zkopírovat `custom_components/attack_heatpump` do `/config/custom_components/`.
2. Restartovat Home Assistant.
3. Nastavení → Zařízení a služby → Přidat integraci → **ATTACK Heat Pump (Unofficial)**.
4. V routeru přesměrovat spojení panelu na Home Assistant, viz níže.

### Přesměrování v routeru

Panel se připojuje na `heatpump.attack.sk`, TCP port 18899. Toto spojení musí
skončit na IP adrese Home Assistantu, port 18899. Příklad pro MikroTik:

```
/ip firewall nat
add chain=dstnat src-address=IP_PANELU protocol=tcp dst-port=18899 action=dst-nat to-addresses=IP_HOME_ASSISTANTU to-ports=18899
add chain=srcnat src-address=IP_PANELU dst-address=IP_HOME_ASSISTANTU protocol=tcp dst-port=18899 action=masquerade
```

Pravidlo omezte na IP adresu panelu. Kdyby platilo i pro Home Assistant, vracelo
by se mu jeho vlastní spojení na server ATTACK. Integrace to pozná a zapíše do logu.

Port 18899 nikdy neotevírejte do internetu, protokol nemá přihlášení ani šifrování.

## Server a aplikace ATTACK

- **Zachovat server zapnuto:** zprávy se předávají výrobci, aplikace funguje dál.
  Při výpadku serveru ho Home Assistant zastoupí.
- **Vypnuto:** čerpadlo mluví jen s Home Assistantem, aplikace nefunguje.

## Pomoc s dalšími modely

Stáhněte diagnostiku zařízení (Nastavení → Zařízení) a přiložte ji k issue.
Obsahuje všechny surové hodnoty, neobsahuje MAC adresu.
