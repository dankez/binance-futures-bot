# Funding Rate & Basis Monitor (Fáza A)

Toto je **prvý krok** validácie funding rate arbitráže na Binance Futures —
podľa dohodnutého plánu ide o čisté **pozorovanie trhu, bez jediného
obchodu**. Cieľom je zistiť, či príležitosť (basis medzi spotom a futures,
funding rate) na Binance vôbec reálne existuje v miere, ktorá prekračuje
transakčné náklady — predtým, než na to postavíš čokoľvek zložitejšie.

## Čo skript robí

- Číta **verejné** dáta z Binance (spot cena, futures mark price, funding
  rate) — **nepotrebuje API kľúč ani prístup k tvojmu účtu.**
- Každých 30 sekúnd (nastaviteľné) zapíše riadok do CSV pre každý sledovaný
  pár: spot cenu, futures cenu, basis %, funding rate, anualizovaný funding,
  odhadované transakčné náklady a "čistú edge" po ich odpočítaní.
- Do konzoly vypisuje živý stav a označí 🚨, keď hodnoty prekročia prah
  nastavený v `config.py`.
- **Neotvára, nezatvára ani nemodifikuje žiadnu pozíciu.**

## Inštalácia

```bash
pip install -r requirements.txt --break-system-packages
```

## Spustenie

```bash
python3 funding_monitor.py
```

Nechaj bežať na pozadí (napr. cez `tmux`, `screen`, alebo ako systemd
službu — rovnaký princíp ako sme riešili pri RPi3 nasadení) **minimálne
2 týždne, ideálne 4**, aby si zachytil rôzne trhové podmienky (nie len
jeden pokojný alebo jeden extrémne volatilný týždeň).

Zastavíš cez `Ctrl+C` — skript dokončí rozpísaný cyklus a čisto skončí.

## Analýza po zbere dát

```bash
python3 analyze_log.py
```

Voliteľné filtre:

```bash
python3 analyze_log.py --symbol BTC/USDT
python3 analyze_log.py --min-net-edge 0.05
```

Výstup ti povie:
- koľko % času bola "teoretická" príležitosť nad tvojimi transakčnými
  nákladmi,
- ako dlho v priemere trvali tieto epizódy (kľúčové — ak trvajú sekundy,
  reálna exekúcia to pravdepodobne nestihne zachytiť),
- ktorý pár mal historicky najviac príležitostí.

## Než uveríš číslam - over si toto

1. **`config.py` → `FEES`**: nastav presne svoje skutočné sadzby (VIP
   level, BNB zľava). Ak použiješ defaultné hodnoty a v skutočnosti máš
   nižšie poplatky, podceníš príležitosti; ak máš vyššie, precenišš ich.
2. **Dĺžka alert epizód**: ak väčšina epizód trvá pod minútu, priestor na
   reálnu (nie simulovanú) exekúciu dvoch nôh naraz je extrémne úzky —
   toto je presne dôvod, prečo táto fáza existuje pred akýmkoľvek písaním
   exekučného kódu.
3. **Konvergencia ceny, nie len funding**: tento monitor meria aj basis
   (rozdiel spot/futures), pretože akademický výskum, na ktorý sme sa
   odvolávali, ukázal, že **dominantný zdroj zisku pri tejto stratégii je
   práve konvergencia ceny, nie samotná platba funding rate**. Ak vidíš
   vysoký funding, ale basis sa dlho nezbieha, obchod môže byť rizikovejší,
   než vyzerá.

## Čo príde po tejto fáze (Fáza B)

Ak analýza ukáže dostatočne časté a dostatočne dlhé príležitosti:
1. Presný model odhadu doby do konvergencie (nie len okamžitý snímok).
2. Simulácia simultánnej exekúcie oboch nôh vrátane realistického
   slippage (nie len "cena v momente signálu").
3. Hard safety limity (max. veľkosť pozície, automatické uzavretie pri
   nevyplnení jednej nohy, limit na počet súbežných párov) — implementované
   MIMO obchodnej logiky, nie ako "naučené" správanie.
4. Testnet nasadenie s reálnou dvojnohou exekúciou, až potom malý živý
   kapitál.

Toto zámerne nešpecifikujeme dopredu v kóde — má to prísť až po tom, čo
Fáza A ukáže, že sa oplatí ísť ďalej.
