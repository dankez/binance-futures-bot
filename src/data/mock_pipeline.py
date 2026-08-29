import os
import pandas as pd
import numpy as np

import src.config as config

def generate_mock_data(symbol: str, periods: int = 1000):
    """Generates mock data for testing purposes if API fails."""
    print(f"Generating mock data for {symbol}...")
    np.random.seed(42)

    dates = pd.date_range(end=pd.Timestamp.utcnow(), periods=periods, freq='h')

    returns = np.random.normal(loc=0.0001, scale=0.01, size=periods)
    prices = 50000 * np.exp(np.cumsum(returns))

    highs = prices * (1 + np.abs(np.random.normal(0, 0.005, size=periods)))
    lows = prices * (1 - np.abs(np.random.normal(0, 0.005, size=periods)))
    opens = np.roll(prices, 1)
    opens[0] = prices[0]

    volumes = np.random.lognormal(mean=10, sigma=1, size=periods)
    funding_rates = np.random.normal(loc=0.0001, scale=0.0005, size=periods)

    df = pd.DataFrame({
        'timestamp': dates,
        'open': opens,
        'high': highs,
        'low': lows,
        'close': prices,
        'volume': volumes,
        'fundingRate': funding_rates
    })
    df.set_index('timestamp', inplace=True)

    df['returns'] = df['close'].pct_change()
    df['sma_10'] = df['close'].rolling(window=10).mean() / df['close'] - 1
    df['sma_50'] = df['close'].rolling(window=50).mean() / df['close'] - 1
    df['volatility_10'] = df['returns'].rolling(window=10).std()

    df.dropna(inplace=True)

    filename = symbol.replace('/', '_') + f"_{config.TIMEFRAME}.csv"
    filepath = os.path.join(config.DATA_DIR, filename)
    df.to_csv(filepath)
    print(f"Mock data saved to {filepath}")
    return df

if __name__ == "__main__":
    for sym in config.SYMBOLS:
        generate_mock_data(sym)
