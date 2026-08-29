"""
Backtesting engine for evaluating the SAC Agent on historical data.
"""

import pandas as pd
import numpy as np

import src.config as config
from src.models.env import BinanceFuturesEnv
from src.models.sac_agent import load_agent
from src.data.binance_pipeline import load_data

def run_backtest(symbol: str) -> pd.DataFrame:
    """Runs a backtest for the specified symbol using the trained SAC agent."""
    print(f"Running backtest for {symbol}...")

    # Load model and data
    model = load_agent(symbol)
    if model is None:
        raise FileNotFoundError("Model not found. Please train first.")

    df = load_data(symbol)

    # We backtest on the out-of-sample (eval) set
    train_size = int(len(df) * 0.8)
    df_eval = df.iloc[train_size:].copy()

    env = BinanceFuturesEnv(df_eval)

    obs, info = env.reset()
    done = False

    # Tracking for metrics
    history = []

    while not done:
        action, _states = model.predict(obs, deterministic=True)
        obs, reward, done, truncated, info = env.step(action)

        # Save state metrics
        step_idx = env.current_step - 1
        record = {
            'timestamp': df_eval.index[step_idx],
            'price': df_eval.iloc[step_idx]['close'],
            'action': float(action[0]),
            'equity': info.get('equity', env.equity),
            'pnl': info.get('pnl', 0),
            'trading_cost': info.get('trading_cost', 0)
        }
        history.append(record)

    res_df = pd.DataFrame(history)
    res_df.set_index('timestamp', inplace=True)

    # Calculate returns series for the equity curve
    res_df['strategy_returns'] = res_df['equity'].pct_change().fillna(0)

    print(f"Backtest completed for {symbol}. Final Equity: {env.equity:.2f}")
    return res_df

if __name__ == "__main__":
    for sym in config.SYMBOLS:
        res = run_backtest(sym)
        print(res.tail())
