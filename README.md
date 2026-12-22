<img src="https://raw.githubusercontent.com/Kavkic/ha-attack-heatpump/main/custom_components/attack_heatpump/brand/icon.png" alt="Jackdaw" width="128">

# ATTACK Heat Pump: neoficiální integrace pro Home Assistant

**Vytápění s Kavkou – projekt Jackdaw** · autor: Jan Kavka

> **⚠️ Neoficiální integrace.** Projekt nevytvořila, neschválila ani nepodporuje
> společnost ATTACK. S dotazy k integraci se neobracejte na výrobce ani na jeho
> servis. Název ATTACK je zde použit jen k označení zařízení, se kterými
> integrace pracuje, a patří svému vlastníkovi.

Místní integrace tepelných čerpadel ATTACK. Panel čerpadla se připojuje přímo
k Home Assistantu, bez ESP a bez dalšího počítače.

*English: part of the Jackdaw project by Vytápění s Kavkou (Jan Kavka). Unofficial local integration for ATTACK heat pumps, not affiliated with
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

## Než začnete: podmínky pro router

> **Bez vhodného routeru integrace nedostane žádná data.** Ověřte si to dřív,
> než ji nainstalujete.

Router v síti, kde je čerpadlo, musí:

1. přesměrovat **odchozí** spojení (DNAT) na TCP port 18899 na jiné zařízení
   v místní síti,
2. omezit toto pravidlo jen na IP adresu panelu čerpadla,
3. přidat k němu maškarádu (SNAT, *hairpin NAT*), pokud je Home Assistant ve
   stejné síti jako panel,
4. přidělit panelu i Home Assistantu stálou IP adresu.

| Router | Použitelnost |
|---|---|
| MikroTik | ano, vyzkoušeno, příkazy jsou níže |
| OpenWrt, OPNsense, pfSense | mají to umět, nevyzkoušeno |
| Běžný domácí router nebo router od operátora | většinou ne |

Obyčejné „přesměrování portů“ **nestačí**. Platí jen pro spojení z internetu
dovnitř, panel se ale připojuje zevnitř ven.

Panel musí být připojený přes tento router a Home Assistant z něj musí být
dostupný. Je-li čerpadlo na jiném místě než Home Assistant, je mezi oběma sítěmi
potřeba VPN. To zatím nebylo vyzkoušeno.

Když router podmínky nesplňuje, můžete ho vyměnit, nebo zkusit náhradní řešení
přes DNS, viz [Jiné routery](#jiné-routery).

## Instalace

1. HACS → Vlastní repozitáře → přidat adresu tohoto repozitáře jako *Integrace*.
   Nebo zkopírovat `custom_components/attack_heatpump` do `/config/custom_components/`.
2. Restartovat Home Assistant.
3. Nastavení → Zařízení a služby → Přidat integraci → **ATTACK Heat Pump (Unofficial) – Jackdaw**.
4. V routeru přesměrovat spojení panelu na Home Assistant, viz níže.

### Přesměrování v routeru

Home Assistant si data z čerpadla sám nestahuje. Panel čerpadla se připojuje
na server výrobce `heatpump.attack.sk`, TCP port 18899, a router musí toto
spojení poslat na Home Assistant:

```
bez přesměrování:  panel → server ATTACK → aplikace
s přesměrováním:   panel → Home Assistant → server ATTACK → aplikace
```

Dokud pravidla nejsou nastavená, je čerpadlo v aplikaci ATTACK online, ale
v Home Assistantu je *Panel* odpojený a ostatní hodnoty nedostupné.

Postup pro MikroTik (WinBox → New Terminal). Místo `IP_PANELU`,
`IP_HOME_ASSISTANTU` a `IP_SERVERU` dosaďte skutečné adresy.

**1. Zjistěte IP adresu panelu.** První příkaz vypíše adresu serveru ATTACK,
druhý spojení na něj. Panel je `SRC-ADDRESS` u spojení na port 18899.

```
:put [:resolve heatpump.attack.sk]
/ip firewall connection print where dst-address~"IP_SERVERU"
```

**2. Panelu nastavte stálou adresu**, jinak pravidla po její změně přestanou
platit. Stálou adresu má mít i Home Assistant.

```
/ip dhcp-server lease make-static [find address=IP_PANELU]
```

**3. Přidejte obě pravidla.** První posílá panel na Home Assistant, druhé
zajistí, že se odpovědi vrátí přes router. Bez druhého spojení v jedné síti
nefunguje.

```
/ip firewall nat add chain=dstnat src-address=IP_PANELU protocol=tcp dst-port=18899 action=dst-nat to-addresses=IP_HOME_ASSISTANTU to-ports=18899 comment="ATTACK-HA"
/ip firewall nat add chain=srcnat src-address=IP_PANELU dst-address=IP_HOME_ASSISTANTU protocol=tcp dst-port=18899 action=masquerade comment="ATTACK-HA"
```

**4. Ukončete stávající spojení panelu.** Pravidla platí jen pro nová spojení,
panel se do pár minut připojí znovu.

```
/ip firewall connection remove [find src-address~"IP_PANELU"]
```

**5. Zkontrolujte výsledek.** Výpis musí mít dva řádky, `dstnat` i `srcnat`,
a počty paketů nesmí zůstat na nule. V Home Assistantu se zapne *Panel*
a objeví se hodnoty.

```
/ip firewall nat print stats where comment="ATTACK-HA"
```

**Vrácení zpět:** po vypnutí pravidel a ukončení spojení (krok 4) mluví panel
zase přímo se serverem ATTACK.

```
/ip firewall nat disable [find comment="ATTACK-HA"]
```

#### Jiné routery

Router musí splňovat [podmínky výše](#než-začnete-podmínky-pro-router). Nastavte
v něm totéž co na MikroTiku: DNAT jen pro adresu panelu a k němu maškarádu.
Běžné „přesměrování portů“ místo toho nepoužívejte, port 18899 by se tím otevřel
do internetu.

Pokud router umí vlastní DNS záznamy, lze zkusit nasměrovat jméno
`heatpump.attack.sk` na IP adresu Home Assistantu. V integraci pak musí zůstat
port 18899. Funguje to jen tehdy, když se panel ptá na adresu serveru přes DNS
routeru, a na čerpadle to zatím nebylo ověřeno. Integrace sama hledá server
ATTACK přes veřejné DNS, takže předávání výrobci tím netrpí.

#### Na co si dát pozor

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
