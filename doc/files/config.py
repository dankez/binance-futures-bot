"""
Konfigurácia pre Funding Rate & Basis Monitor (Binance).

DÔLEŽITÉ: Tento modul obsahuje LEN parametre na pozorovanie trhu.
Neobsahuje API kľúče na obchodovanie - monitor používa iba verejné
(public) REST endpointy Binance, ktoré nevyžadujú autentifikáciu.
"""

# ──────────────────────────────────────────────────────────────
# Páry, ktoré chceme sledovať (musia existovať aj na spote, aj na
# USDT-M perpetual futures, inak sa basis nedá spočítať).
# ──────────────────────────────────────────────────────────────
SYMBOLS = [
    "BTC/USDT",
    "ETH/USDT",
    "SOL/USDT",
    "BNB/USDT",
    "XRP/USDT",
]

# ──────────────────────────────────────────────────────────────
# Interval dopytovania (v sekundách). Binance verejné REST limity
# sú pomerne veľkorysé, ale netreba ich zbytočne zaťažovať.
# 30 s je rozumný kompromis medzi čerstvosťou dát a počtom requestov.
# ──────────────────────────────────────────────────────────────
POLL_INTERVAL_SECONDS = 30

# ──────────────────────────────────────────────────────────────
# Predpokladané poplatky (VeriFY si aktuálne sadzby pre svoj účet -
# líšia sa podľa VIP levelu, BNB zľavy, promo akcií atď.)
# Toto sú konzervatívne "bežný retail účet bez zliav" hodnoty.
# ──────────────────────────────────────────────────────────────
FEES = {
    "spot_taker": 0.0010,      # 0.10 %
    "spot_maker": 0.0010,      # 0.10 %
    "futures_taker": 0.0004,   # 0.04 %
    "futures_maker": 0.0002,   # 0.02 %
}

# Round-trip náklady pre delta-neutrálnu pozíciu (spot buy + futures
# short, obe nohy otvorené AJ zatvorené = 4 exekúcie).
# Konzervatívne počítame so všetkými nohami ako "taker" (najhorší prípad,
# keďže pri arbitráži často potrebuješ okamžitú exekúciu, nie limitku).
ROUND_TRIP_COST_ESTIMATE = (
    2 * FEES["spot_taker"] + 2 * FEES["futures_taker"]
)  # otvorenie + zatvorenie oboch nôh

# ──────────────────────────────────────────────────────────────
# Prah, od ktorého považujeme funding/basis za "potenciálne zaujímavý"
# na ÚČELY LOGOVANIA (nie automatického obchodovania!).
# Toto je len filter na to, čo sa vypíše ako ALERT do konzoly,
# do CSV sa zapisuje úplne všetko bez ohľadu na prah.
# ──────────────────────────────────────────────────────────────
ALERT_ANNUALIZED_FUNDING_THRESHOLD = 0.15  # 15% p.a. - orientačná hranica
ALERT_BASIS_THRESHOLD = 0.0015             # 0.15% - musí byť nad round-trip cost

# ──────────────────────────────────────────────────────────────
# Kam sa ukladajú dáta
# ──────────────────────────────────────────────────────────────
LOG_DIR = "logs"
CSV_FILENAME_TEMPLATE = "funding_basis_log_{date}.csv"

# Binance funding sa platí každých 8 hodín (niektoré páry/obdobia 4h -
# monitor si to over dynamicky z API, toto je len fallback hodnota).
DEFAULT_FUNDING_INTERVAL_HOURS = 8
