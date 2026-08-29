#!/usr/bin/env python3
"""
Analýza nazbieraných dát z funding_monitor.py.

Spusti toto PO tom, čo necháš monitor bežať aspoň 1-2 týždne (ideálne 4),
aby si videl dáta naprieč rôznymi trhovými podmienkami.

POUŽITIE:
    python3 analyze_log.py
    python3 analyze_log.py --symbol BTC/USDT
    python3 analyze_log.py --min-net-edge 0.05

Skript odpovedá na otázky:
    - Koľko % času bola daná príležitosť nad transakčnými nákladmi?
    - Aký bol priemerný a maximálny net_edge naprieč pármi?
    - Ako dlho v priemere trvali "alert" epizódy (súvislé úseky nad prahom)?
    - Ktorý pár mal najviac reálnych príležitostí?

Toto NIE JE simulácia obchodovania (na to treba oveľa prísnejší backtest
so skutočným modelovaním konvergencie a slippage) - je to len rýchly
prieskumný pohľad na to, či sa oplatí ísť ďalej do Fázy B.
"""

import argparse
import csv
import glob
import os
from collections import defaultdict
from datetime import datetime
from statistics import mean, median, stdev

import config


def load_all_rows(symbol_filter=None):
    pattern = os.path.join(config.LOG_DIR, "funding_basis_log_*.csv")
    files = sorted(glob.glob(pattern))
    if not files:
        print(f"Nenašiel som žiadne CSV logy v priečinku '{config.LOG_DIR}'.")
        print("Najprv spusti funding_monitor.py a nechaj ho bežať aspoň niekoľko dní.")
        return []

    rows = []
    for path in files:
        with open(path, "r", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if symbol_filter and row["symbol"] != symbol_filter:
                    continue
                rows.append(row)
    return rows


def to_float(row, key):
    try:
        return float(row[key])
    except (KeyError, ValueError, TypeError):
        return None


def group_by_symbol(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["symbol"]].append(row)
    return grouped


def compute_alert_episodes(rows):
    """
    Spočíta súvislé úseky, kde bol alert_flag == 'YES', a ich dĺžku
    (v počte tickov - pre presný čas si priprav interval z configu).
    """
    episodes = []
    current_len = 0
    for row in rows:
        if row.get("alert_flag") == "YES":
            current_len += 1
        else:
            if current_len > 0:
                episodes.append(current_len)
            current_len = 0
    if current_len > 0:
        episodes.append(current_len)
    return episodes


def print_symbol_summary(symbol, rows):
    net_edges = [v for v in (to_float(r, "net_edge_after_costs_pct") for r in rows) if v is not None]
    basis_vals = [v for v in (to_float(r, "basis_pct") for r in rows) if v is not None]
    funding_ann_vals = [v for v in (to_float(r, "funding_rate_annualized_pct") for r in rows) if v is not None]
    alert_count = sum(1 for r in rows if r.get("alert_flag") == "YES")
    total = len(rows)

    print(f"\n{'='*70}")
    print(f"  {symbol}")
    print(f"{'='*70}")
    print(f"  Počet záznamov (tickov):        {total}")
    if total == 0:
        return

    pct_alert_time = 100.0 * alert_count / total
    print(f"  Čas nad alert prahom:            {pct_alert_time:.1f}% ({alert_count}/{total} tickov)")

    if net_edges:
        print(f"  Net edge po nákladoch (%):")
        print(f"      priemer:  {mean(net_edges):+.3f}%")
        print(f"      medián:   {median(net_edges):+.3f}%")
        print(f"      max:      {max(net_edges):+.3f}%")
        print(f"      min:      {min(net_edges):+.3f}%")
        if len(net_edges) > 1:
            print(f"      std dev:  {stdev(net_edges):.3f}%")
        positive_edge_pct = 100.0 * sum(1 for v in net_edges if v > 0) / len(net_edges)
        print(f"      % času s KLADNÝM net edge:  {positive_edge_pct:.1f}%")

    if basis_vals:
        print(f"  Basis (spot vs. futures, %):")
        print(f"      priemer:  {mean(basis_vals):+.4f}%")
        print(f"      max abs:  {max(abs(v) for v in basis_vals):.4f}%")

    if funding_ann_vals:
        print(f"  Anualizovaný funding (%):")
        print(f"      priemer:  {mean(funding_ann_vals):+.2f}%")
        print(f"      max abs:  {max(abs(v) for v in funding_ann_vals):.2f}%")

    episodes = compute_alert_episodes(rows)
    if episodes:
        avg_ticks = mean(episodes)
        avg_minutes = avg_ticks * config.POLL_INTERVAL_SECONDS / 60.0
        print(f"  Alert epizódy: {len(episodes)}, priemerná dĺžka ~{avg_minutes:.1f} min "
              f"({avg_ticks:.1f} tickov)")
    else:
        print(f"  Alert epizódy: žiadne za sledované obdobie.")


def print_overall_recommendation(grouped):
    print(f"\n{'='*70}")
    print("  CELKOVÉ ZHRNUTIE A ORIENTAČNÉ ODPORÚČANIE")
    print(f"{'='*70}")

    any_data = False
    best_symbol = None
    best_positive_pct = -1.0

    for symbol, rows in grouped.items():
        net_edges = [v for v in (to_float(r, "net_edge_after_costs_pct") for r in rows) if v is not None]
        if not net_edges:
            continue
        any_data = True
        positive_pct = 100.0 * sum(1 for v in net_edges if v > 0) / len(net_edges)
        if positive_pct > best_positive_pct:
            best_positive_pct = positive_pct
            best_symbol = symbol

    if not any_data:
        print("  Zatiaľ nedostatok dát na odporúčanie. Nechaj monitor bežať dlhšie.")
        return

    print(f"  Symbol s najvyšším podielom času nad transakčnými nákladmi: {best_symbol} "
          f"({best_positive_pct:.1f}% času kladný net edge)")
    print()
    print("  Toto číslo NEHOVORÍ, koľko by si reálne zarobil - hovorí len,")
    print("  ako často teoretická príležitosť existovala. Pred prechodom do Fázy B")
    print("  (skutočné obchody na testnete) si over najmä:")
    print("    1. Či sa 'alert' momenty zhlukujú (napr. len počas 1-2 volatilných dní),")
    print("       alebo sú rozložené rovnomerne naprieč celým obdobím.")
    print("    2. Priemernú dĺžku alert epizódy - ak trvá sekundy, real-world slippage")
    print("       a latencia ti pravdepodobne edge zjedia skôr, než stihneš vstúpiť.")
    print("    3. Že round-trip cost v config.py zodpovedá TVOJIM skutočným poplatkom")
    print("       (VIP level, BNB zľava, promo sadzby).")


def main():
    parser = argparse.ArgumentParser(description="Analýza funding/basis logov.")
    parser.add_argument("--symbol", default=None, help="Filtrovať len na jeden symbol, napr. BTC/USDT")
    parser.add_argument("--min-net-edge", type=float, default=None,
                         help="Zobraziť len riadky s net_edge_after_costs_pct nad touto hodnotou (%%)")
    args = parser.parse_args()

    rows = load_all_rows(symbol_filter=args.symbol)
    if not rows:
        return

    if args.min_net_edge is not None:
        rows = [r for r in rows if (to_float(r, "net_edge_after_costs_pct") or -999) >= args.min_net_edge]
        print(f"Filter: net_edge_after_costs_pct >= {args.min_net_edge}% -> {len(rows)} záznamov")

    grouped = group_by_symbol(rows)

    print(f"\nNačítaných {len(rows)} záznamov naprieč {len(grouped)} pármi.")
    if rows:
        timestamps = [r["timestamp_utc"] for r in rows if r.get("timestamp_utc")]
        if timestamps:
            print(f"Obdobie: {min(timestamps)}  →  {max(timestamps)}")

    for symbol, sym_rows in sorted(grouped.items()):
        print_symbol_summary(symbol, sym_rows)

    print_overall_recommendation(grouped)


if __name__ == "__main__":
    main()
