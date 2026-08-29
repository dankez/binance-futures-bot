#!/usr/bin/env python3
"""
Funding Rate & Basis Monitor pre Binance (Spot + USDT-M Futures).

ÚČEL (Fáza A z vývojového plánu):
    Tento skript NEOBCHODUJE. Iba pozoruje a zaznamenáva:
      - aktuálny funding rate na perpetual futures
      - rozdiel medzi spot a futures cenou (basis)
      - anualizovaný odhad výnosu z funding
      - či by daná príležitosť po odpočítaní poplatkov vôbec
        prekročila transakčné náklady

    Cieľ: po 2-4 týždňoch behu vieš odpovedať na otázku
    "koľko reálnych, ziskových príležitostí sa objavilo, ako dlho
    trvali a aký bol reálny (nie teoretický) priestor na zisk?"
    -- BEZ toho, aby si riskoval jediné euro.

POUŽITIE:
    pip install ccxt --break-system-packages
    python3 funding_monitor.py

VÝSTUP:
    logs/funding_basis_log_YYYY-MM-DD.csv  (jeden riadok na pár na tick)

Autentifikácia: NIE JE POTREBNÁ. Skript používa iba verejné (public)
Binance REST endpointy cez ccxt (fetch_ticker, fetch_funding_rate).
"""

import csv
import logging
import os
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import config

try:
    import ccxt
except ImportError:
    print(
        "Chýba knižnica 'ccxt'. Nainštaluj ju príkazom:\n"
        "    pip install ccxt --break-system-packages\n"
    )
    sys.exit(1)


# ──────────────────────────────────────────────────────────────
# Logovanie do konzoly (nezávislé od CSV logu s dátami)
# ──────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("funding_monitor")


class GracefulShutdown:
    """Umožní čisto ukončiť slučku cez Ctrl+C bez straty rozpísaného riadku."""

    def __init__(self):
        self.shutdown_requested = False
        signal.signal(signal.SIGINT, self._handler)
        signal.signal(signal.SIGTERM, self._handler)

    def _handler(self, signum, frame):
        log.info("Prijatý signál na ukončenie, dokončujem aktuálny cyklus...")
        self.shutdown_requested = True


def build_exchanges():
    """
    Vytvorí dve ccxt inštancie: jednu pre Binance Spot, druhú pre
    Binance USDT-M Futures. Obe bez API kľúčov - iba verejné dáta.
    """
    spot = ccxt.binance({
        "enableRateLimit": True,
        "options": {"defaultType": "spot"},
    })
    futures = ccxt.binance({
        "enableRateLimit": True,
        "options": {"defaultType": "future"},
    })
    return spot, futures


def ensure_log_dir():
    Path(config.LOG_DIR).mkdir(parents=True, exist_ok=True)


def get_csv_path():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    filename = config.CSV_FILENAME_TEMPLATE.format(date=today)
    return os.path.join(config.LOG_DIR, filename)


def init_csv_if_needed(path):
    """Vytvorí CSV s hlavičkou, ak ešte neexistuje."""
    if not os.path.exists(path):
        with open(path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "timestamp_utc",
                "symbol",
                "spot_price",
                "futures_mark_price",
                "basis_pct",
                "funding_rate_raw",
                "funding_interval_hours",
                "funding_rate_annualized_pct",
                "round_trip_cost_pct",
                "net_edge_after_costs_pct",
                "alert_flag",
            ])


def fetch_pair_data(spot, futures, symbol):
    """
    Stiahne pre daný symbol:
      - spot cenu (posledný trade / mid)
      - futures mark price
      - aktuálny funding rate a interval platby

    Vracia dict alebo None pri chybe (chyba sa loguje, slučka pokračuje ďalej).
    """
    try:
        spot_ticker = spot.fetch_ticker(symbol)
        spot_price = spot_ticker.get("last") or spot_ticker.get("close")

        futures_ticker = futures.fetch_ticker(symbol)
        futures_price = (
            futures_ticker.get("last")
            or futures_ticker.get("close")
            or futures_ticker.get("info", {}).get("markPrice")
        )

        # fetch_funding_rate vracia aktuálny (najbližší) funding rate
        funding_info = futures.fetch_funding_rate(symbol)
        funding_rate_raw = funding_info.get("fundingRate")

        # Binance zvyčajne platí funding každých 8h, ale niektoré páry
        # a obdobia môžu mať iný interval - skús ho vytiahnuť z info,
        # inak použi fallback z configu.
        interval_hours = config.DEFAULT_FUNDING_INTERVAL_HOURS
        raw_info = funding_info.get("info", {})
        if "fundingIntervalHours" in raw_info:
            try:
                interval_hours = float(raw_info["fundingIntervalHours"])
            except (TypeError, ValueError):
                pass

        if spot_price is None or futures_price is None or funding_rate_raw is None:
            log.warning(f"{symbol}: neúplné dáta z API, preskakujem tento tick.")
            return None

        return {
            "symbol": symbol,
            "spot_price": float(spot_price),
            "futures_price": float(futures_price),
            "funding_rate_raw": float(funding_rate_raw),
            "funding_interval_hours": interval_hours,
        }

    except ccxt.NetworkError as e:
        log.warning(f"{symbol}: sieťová chyba ({e}), skúsim znova o {config.POLL_INTERVAL_SECONDS}s.")
        return None
    except ccxt.ExchangeError as e:
        log.error(f"{symbol}: chyba burzy ({e}). Over, či je symbol správne zapísaný.")
        return None
    except Exception as e:
        log.error(f"{symbol}: neočakávaná chyba ({e}).")
        return None


def compute_metrics(data):
    """
    Z surových dát spočíta basis, anualizovaný funding a čistú edge
    po odpočítaní odhadovaných transakčných nákladov.
    """
    spot_price = data["spot_price"]
    futures_price = data["futures_price"]
    funding_rate_raw = data["funding_rate_raw"]
    interval_hours = data["funding_interval_hours"]

    # Basis: kladný = futures drahšie ako spot (typicky bullish sentiment)
    basis_pct = (futures_price - spot_price) / spot_price

    # Anualizácia funding rate: koľko platieb za rok pri danom intervale
    payments_per_year = (365 * 24) / interval_hours
    funding_annualized_pct = funding_rate_raw * payments_per_year

    round_trip_cost_pct = config.ROUND_TRIP_COST_ESTIMATE

    # Čistá edge = absolútna hodnota anualizovaného funding mínus
    # jednorazové transakčné náklady (toto NIE JE presný PnL model,
    # je to hrubý orientačný filter na to, či sa vôbec oplatí sa pozerať
    # bližšie na daný moment).
    net_edge_pct = abs(funding_annualized_pct) - round_trip_cost_pct

    alert = (
        abs(funding_annualized_pct) >= config.ALERT_ANNUALIZED_FUNDING_THRESHOLD
        or abs(basis_pct) >= config.ALERT_BASIS_THRESHOLD
    )

    return {
        "basis_pct": basis_pct,
        "funding_annualized_pct": funding_annualized_pct,
        "round_trip_cost_pct": round_trip_cost_pct,
        "net_edge_pct": net_edge_pct,
        "alert": alert,
    }


def log_row(csv_path, symbol, data, metrics):
    timestamp = datetime.now(timezone.utc).isoformat()
    with open(csv_path, "a", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            timestamp,
            symbol,
            f"{data['spot_price']:.6f}",
            f"{data['futures_price']:.6f}",
            f"{metrics['basis_pct'] * 100:.4f}",
            f"{data['funding_rate_raw']:.8f}",
            f"{data['funding_interval_hours']:.1f}",
            f"{metrics['funding_annualized_pct'] * 100:.2f}",
            f"{metrics['round_trip_cost_pct'] * 100:.3f}",
            f"{metrics['net_edge_pct'] * 100:.3f}",
            "YES" if metrics["alert"] else "no",
        ])


def print_status_line(symbol, data, metrics):
    marker = "🚨" if metrics["alert"] else "  "
    log.info(
        f"{marker} {symbol:10s} | spot={data['spot_price']:>12.4f} "
        f"fut={data['futures_price']:>12.4f} | "
        f"basis={metrics['basis_pct']*100:+7.4f}% | "
        f"funding_ann={metrics['funding_annualized_pct']*100:+8.2f}% | "
        f"net_edge={metrics['net_edge_pct']*100:+7.3f}%"
    )


def main():
    log.info("=" * 78)
    log.info("Funding Rate & Basis Monitor - Binance (LEN pozorovanie, žiadne obchody)")
    log.info(f"Sledované páry: {', '.join(config.SYMBOLS)}")
    log.info(f"Interval dopytovania: {config.POLL_INTERVAL_SECONDS}s")
    log.info(f"Odhad round-trip nákladov: {config.ROUND_TRIP_COST_ESTIMATE*100:.3f}%")
    log.info("=" * 78)

    ensure_log_dir()
    spot, futures = build_exchanges()
    shutdown = GracefulShutdown()

    tick_count = 0
    error_count = 0

    while not shutdown.shutdown_requested:
        csv_path = get_csv_path()  # prepočíta sa denne (rotácia súboru podľa dátumu)
        init_csv_if_needed(csv_path)

        tick_count += 1
        log.info(f"--- Tick #{tick_count} ---")

        for symbol in config.SYMBOLS:
            data = fetch_pair_data(spot, futures, symbol)
            if data is None:
                error_count += 1
                continue

            metrics = compute_metrics(data)
            log_row(csv_path, symbol, data, metrics)
            print_status_line(symbol, data, metrics)

        if shutdown.shutdown_requested:
            break

        time.sleep(config.POLL_INTERVAL_SECONDS)

    log.info(f"Monitor ukončený. Celkovo {tick_count} tickov, {error_count} chybových odpovedí.")
    log.info(f"Dáta nájdeš v: {os.path.abspath(config.LOG_DIR)}")


if __name__ == "__main__":
    main()
