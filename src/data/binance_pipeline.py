"""
Data pipeline for fetching and preprocessing Binance Futures data.
"""

import os
import time
import ccxt
import pandas as pd
from typing import List, Optional

import src.config as config

def get_binance_client() -> ccxt.binance:
    """Initializes and returns a ccxt Binance client for futures."""
    client = ccxt.binance({
        'enableRateLimit': True,
        'options': {
            'defaultType': 'future',
        }
    })
    if config.USE_TESTNET:
        client.set_sandbox_mode(True)
    return client

def fetch_ohlcv(symbol: str, timeframe: str = config.TIMEFRAME, limit: int = config.LIMIT) -> pd.DataFrame:
    """Fetches OHLCV data for a given symbol."""
    client = get_binance_client()
    try:
        ohlcv = client.fetch_ohlcv(symbol, timeframe, limit=limit)
        df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
        df.set_index('timestamp', inplace=True)
        return df
    except Exception as e:
        print(f"Error fetching OHLCV for {symbol}: {e}")
        return pd.DataFrame()

def fetch_funding_rates(symbol: str, limit: int = 1000) -> pd.DataFrame:
    """
    Fetches historical funding rates. Note that ccxt's support for historical
    funding rates might vary depending on the exchange and method.
    Using standard fetch_funding_rate_history if available.
    """
    client = get_binance_client()
    try:
        if client.has['fetchFundingRateHistory']:
            # Fetch funding history
            funding = client.fetch_funding_rate_history(symbol, limit=limit)
            df = pd.DataFrame(funding)
            if not df.empty and 'timestamp' in df.columns:
                df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
                df.set_index('timestamp', inplace=True)
                # Keep relevant columns
                if 'fundingRate' in df.columns:
                    df = df[['fundingRate']]
                return df
        return pd.DataFrame()
    except Exception as e:
        print(f"Error fetching funding rate for {symbol}: {e}")
        return pd.DataFrame()

def prepare_data(symbol: str) -> pd.DataFrame:
    """Fetches OHLCV and funding data, merges them and adds technical indicators."""
    print(f"Fetching data for {symbol}...")
    df_ohlcv = fetch_ohlcv(symbol)
    if df_ohlcv.empty:
        return pd.DataFrame()

    df_funding = fetch_funding_rates(symbol)

    # Merge on nearest timestamp if necessary, or just forward fill
    # Funding rate is typically every 8h. We'll join and forward fill
    df = df_ohlcv.copy()
    if not df_funding.empty:
        # Resample funding to timeframe
        df_funding = df_funding.resample(config.TIMEFRAME).ffill()
        df = df.join(df_funding, how='left')
        df['fundingRate'] = df['fundingRate'].ffill().fillna(0.0)
    else:
        df['fundingRate'] = 0.0

    # Add basic features (Returns, Moving Averages)
    df['returns'] = df['close'].pct_change()
    df['sma_10'] = df['close'].rolling(window=10).mean() / df['close'] - 1
    df['sma_50'] = df['close'].rolling(window=50).mean() / df['close'] - 1

    # Volatility
    df['volatility_10'] = df['returns'].rolling(window=10).std()

    # Drop NaNs created by rolling windows
    df.dropna(inplace=True)

    # Save to CSV
    filename = symbol.replace('/', '_') + f"_{config.TIMEFRAME}.csv"
    filepath = os.path.join(config.DATA_DIR, filename)
    df.to_csv(filepath)
    print(f"Data saved to {filepath}")

    return df

def load_data(symbol: str) -> pd.DataFrame:
    """Loads prepared data from CSV if exists, else fetches it. Falls back to mock data if fetch fails."""
    filename = symbol.replace('/', '_') + f"_{config.TIMEFRAME}.csv"
    filepath = os.path.join(config.DATA_DIR, filename)
    if os.path.exists(filepath):
        df = pd.read_csv(filepath, index_col='timestamp', parse_dates=True)
        return df
    else:
        df = prepare_data(symbol)
        if df.empty:
            from src.data.mock_pipeline import generate_mock_data
            df = generate_mock_data(symbol)
        return df

if __name__ == "__main__":
    for sym in config.SYMBOLS:
        prepare_data(sym)
