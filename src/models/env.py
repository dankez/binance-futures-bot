"""
Gymnasium environment for Binance futures trading.
"""

import gymnasium as gym
from gymnasium import spaces
import numpy as np
import pandas as pd

import src.config as config

class BinanceFuturesEnv(gym.Env):
    """
    Custom Environment that follows gym interface.
    Simplified simulated trading environment for a single asset on Binance Futures.
    Action Space: continuous [-1, 1], where -1 is 100% short and 1 is 100% long.
    State Space: price history, technical indicators, current balance, and position.
    """
    metadata = {'render_modes': ['human']}

    def __init__(self, df: pd.DataFrame, initial_balance: float = config.INITIAL_BALANCE):
        super(BinanceFuturesEnv, self).__init__()

        self.df = df.reset_index()
        self.initial_balance = initial_balance

        # Action space: target position from -1 (max short) to +1 (max long)
        self.action_space = spaces.Box(low=-1, high=1, shape=(1,), dtype=np.float32)

        # State:
        # [open, high, low, close, volume, returns, sma_10, sma_50, volatility_10, fundingRate, position, balance_ratio]
        self.feature_columns = ['open', 'high', 'low', 'close', 'volume', 'returns', 'sma_10', 'sma_50', 'volatility_10', 'fundingRate']

        # Observation space dimension
        obs_dim = len(self.feature_columns) + 2
        self.observation_space = spaces.Box(low=-np.inf, high=np.inf, shape=(obs_dim,), dtype=np.float32)

        self.current_step = 0
        self.balance = self.initial_balance
        self.position = 0.0 # From -1 to 1 (fraction of capital)
        self.equity = self.initial_balance

    def _next_observation(self):
        row = self.df.iloc[self.current_step]
        features = row[self.feature_columns].values.astype(np.float32)

        # Normalize/scale some features to keep NN inputs sensible
        features[0:4] = features[0:4] / self.df.iloc[0]['close']  # Prices scaled by initial price
        features[4] = features[4] / self.df['volume'].max()       # Volume scaled by max

        obs = np.append(features, [self.position, self.equity / self.initial_balance])
        return obs.astype(np.float32)

    def step(self, action):
        self.current_step += 1

        if self.current_step >= len(self.df) - 1:
            return self._next_observation(), 0, True, False, {}

        # 1. Execute action (adjust position)
        target_position = float(action[0])
        current_price = self.df.iloc[self.current_step]['close']
        prev_price = self.df.iloc[self.current_step - 1]['close']

        # 2. Calculate PnL from previous step to this step
        price_change_pct = (current_price - prev_price) / prev_price

        # Profit/loss from position
        pnl = self.position * self.equity * price_change_pct

        # Funding rate effect (assuming step is 1 funding interval for simplicity or applying fractionally)
        # In reality, this requires tracking funding intervals exactly.
        funding_rate = self.df.iloc[self.current_step]['fundingRate']
        funding_payment = -1 * self.position * self.equity * funding_rate

        # 3. Calculate costs of changing position
        position_change = target_position - self.position
        trade_value = abs(position_change) * self.equity
        # Assume Taker fee for now
        trading_cost = trade_value * config.TAKER_FEE
        slippage_cost = trade_value * config.SLIPPAGE

        # Update equity
        self.equity = self.equity + pnl + funding_payment - trading_cost - slippage_cost
        self.position = target_position

        # Calculate reward (change in equity, normalized)
        reward = (self.equity - self.initial_balance) / self.initial_balance

        # Check if ruined
        done = self.equity <= 0

        obs = self._next_observation()

        info = {
            'equity': self.equity,
            'pnl': pnl,
            'trading_cost': trading_cost
        }

        return obs, reward, done, False, info

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        self.current_step = 0
        self.balance = self.initial_balance
        self.equity = self.initial_balance
        self.position = 0.0

        return self._next_observation(), {}

    def render(self, mode='human'):
        print(f"Step: {self.current_step}, Equity: {self.equity:.2f}, Position: {self.position:.2f}")
