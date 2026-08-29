"""
Main entrypoint for the Binance Futures Bot (Phase B R&D).
This script demonstrates the end-to-end process:
1. Data fetching & preparation
2. Model training (SAC)
3. Backtesting
4. Metrics calculation (DSR / PBO)
"""

import sys
import os

# Add root directory to python path if not there
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.data.binance_pipeline import load_data
from src.models.sac_agent import train_agent
from src.backtest.engine import run_backtest
from src.backtest.metrics import calculate_sharpe, calculate_pbo_and_dsr, generate_mock_trials
import src.config as config

def main():
    print("="*60)
    print(" BINANCE FUTURES SAC BOT - End-to-End Pipeline Demo")
    print("="*60)

    # Let's run the pipeline for one symbol
    symbol = config.SYMBOLS[0]

    # 1. Prepare Data
    print(f"\n[1] Preparing Data for {symbol}...")
    df = load_data(symbol)
    print(f"Data shape: {df.shape}")

    # 2. Train SAC Agent
    print(f"\n[2] Training SAC Agent for {symbol}...")
    train_agent(symbol)

    # 3. Run Backtest
    print(f"\n[3] Running Backtest on Out-of-Sample data...")
    res_df = run_backtest(symbol)

    # 4. Calculate Metrics
    print(f"\n[4] Calculating Robustness Metrics...")
    actual_returns = res_df['strategy_returns']
    sharpe = calculate_sharpe(actual_returns)

    # Generate mock trials to simulate a hyperparameter search
    print("Simulating hyperparameter search trials to compute PBO and DSR...")
    mock_trials = generate_mock_trials(actual_returns, num_trials=20)

    dsr, pbo = calculate_pbo_and_dsr(mock_trials, actual_returns)

    print("-" * 40)
    print(" FINAL RESULTS ")
    print("-" * 40)
    print(f"Symbol: {symbol}")
    print(f"Out-of-Sample Sharpe Ratio: {sharpe:.4f}")
    print(f"Deflated Sharpe Ratio (DSR): {dsr:.4f}")
    print(f"Prob. of Backtest Overfitting (PBO): {pbo:.2%}")
    print("-" * 40)

    if dsr > 0.9:
        print("=> Model passes the Deflated Sharpe Ratio check. (DSR > 90%)")
    else:
        print("=> WARNING: Model failed DSR check. Likely overfitted or insufficient edge.")
        print("   Do not deploy to production. Refine features or training.")

if __name__ == "__main__":
    main()
