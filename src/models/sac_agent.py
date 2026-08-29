"""
SAC Agent model logic and training scripts.
"""

import os
from stable_baselines3 import SAC
from stable_baselines3.common.env_util import make_vec_env
from stable_baselines3.common.callbacks import EvalCallback

import src.config as config
from src.models.env import BinanceFuturesEnv
from src.data.binance_pipeline import load_data

def train_agent(symbol: str):
    print(f"Loading data for {symbol} to train SAC...")
    df = load_data(symbol)

    # Split data to train/eval
    train_size = int(len(df) * 0.8)
    df_train = df.iloc[:train_size]
    df_eval = df.iloc[train_size:]

    env_train = BinanceFuturesEnv(df_train)
    env_eval = BinanceFuturesEnv(df_eval)

    # Use config SAC params
    model = SAC("MlpPolicy", env_train, verbose=1, **config.SAC_PARAMS)

    eval_callback = EvalCallback(env_eval,
                                 best_model_save_path=config.MODEL_DIR,
                                 log_path=config.MODEL_DIR,
                                 eval_freq=5000,
                                 deterministic=True, render=False)

    print(f"Starting SAC training for {symbol} over {config.TRAIN_TIMESTEPS} timesteps...")
    model.learn(total_timesteps=config.TRAIN_TIMESTEPS, callback=eval_callback)

    model_path = os.path.join(config.MODEL_DIR, f"sac_{symbol.replace('/', '_')}")
    model.save(model_path)
    print(f"Model saved to {model_path}")

    return model

def load_agent(symbol: str):
    model_path = os.path.join(config.MODEL_DIR, f"sac_{symbol.replace('/', '_')}")
    if os.path.exists(model_path + ".zip"):
        return SAC.load(model_path)
    else:
        print(f"Model for {symbol} not found.")
        return None

if __name__ == "__main__":
    for sym in config.SYMBOLS:
        train_agent(sym)
