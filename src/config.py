"""
Configuration file for the Binance Futures SAC Trading Bot.
Contains global settings, ML hyperparameters, and API variables.
"""

import os

# ──────────────────────────────────────────────────────────────
# 1. API & Data Configuration
# ──────────────────────────────────────────────────────────────
BINANCE_API_KEY = os.getenv("BINANCE_API_KEY", "")
BINANCE_API_SECRET = os.getenv("BINANCE_API_SECRET", "")
USE_TESTNET = False

# Symbols for trading and data fetching
SYMBOLS = [
    "BTC/USDT",
    "ETH/USDT"
]

TIMEFRAME = "1h"
LIMIT = 1000

# Where to store data and models
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models")

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(MODEL_DIR, exist_ok=True)

# ──────────────────────────────────────────────────────────────
# 2. Trading / Backtest Environment Configuration
# ──────────────────────────────────────────────────────────────
INITIAL_BALANCE = 10000.0

# Trading Fees (Futures) - Maker and Taker
MAKER_FEE = 0.0002
TAKER_FEE = 0.0004
SLIPPAGE = 0.0001  # 0.01% simulated slippage

# Reward shaping parameters
REWARD_SCALING = 1.0

# ──────────────────────────────────────────────────────────────
# 3. SAC Model Hyperparameters
# ──────────────────────────────────────────────────────────────
SAC_PARAMS = {
    "learning_rate": 3e-4,
    "buffer_size": 100000,
    "learning_starts": 1000,
    "batch_size": 256,
    "tau": 0.005,
    "gamma": 0.99,
    "ent_coef": "auto",
    "target_update_interval": 1,
    "train_freq": 1,
    "gradient_steps": 1,
    "policy_kwargs": dict(net_arch=[256, 256]),
}

TRAIN_TIMESTEPS = 1000
