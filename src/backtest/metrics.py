"""
Metrics and validation modules.
Computes Sharpe, Probability of Backtest Overfitting (PBO),
and Deflated Sharpe Ratio (DSR) to avoid deploying overfitted models.
"""

import numpy as np
import pandas as pd
import scipy.stats as stats

def calculate_sharpe(returns: pd.Series, risk_free_rate: float = 0.0, periods_per_year: int = 365*24) -> float:
    """Calculate annualized Sharpe Ratio."""
    mean_ret = returns.mean()
    std_ret = returns.std()

    if std_ret == 0:
        return 0.0

    sharpe = (mean_ret - risk_free_rate) / std_ret
    return sharpe * np.sqrt(periods_per_year)


def calculate_pbo_and_dsr(trials_returns: list, actual_returns: pd.Series, periods_per_year: int = 365*24):
    """
    Computes an estimate for Deflated Sharpe Ratio (DSR) and
    Probability of Backtest Overfitting (PBO).

    trials_returns: list of pd.Series, where each series is the returns from a backtest trial (hyperparam search).
    actual_returns: pd.Series of the selected model's returns.
    """

    # Calculate Sharpe for all trials
    trial_sharpes = [calculate_sharpe(r, periods_per_year=periods_per_year) for r in trials_returns]

    if not trial_sharpes:
        return 0.0, 1.0 # default if no trials

    actual_sharpe = calculate_sharpe(actual_returns, periods_per_year=periods_per_year)

    # 1. Deflated Sharpe Ratio (DSR)
    # Uses the maximum expected Sharpe from the trials to deflate the actual Sharpe
    # E[max(Z)] approx (1 - gamma)*Z^-1(1 - 1/N) + gamma * Z^-1(1 - 1/(N*e))
    # where gamma is Euler-Mascheroni constant
    # A simpler approximation for DSR uses the standard deviation of trials
    N = len(trial_sharpes)
    std_sharpes = np.std(trial_sharpes)
    euler_mascheroni = 0.5772156649
    expected_max_sharpe = np.mean(trial_sharpes) + std_sharpes * (
        (1 - euler_mascheroni) * stats.norm.ppf(1 - 1/N) + euler_mascheroni * stats.norm.ppf(1 - 1/(N * np.e))
    ) if N > 1 else np.mean(trial_sharpes)

    # Calculate skewness and kurtosis of actual returns
    skew = stats.skew(actual_returns)
    kurtosis = stats.kurtosis(actual_returns)

    # DSR calculation (Bailey and Lopez de Prado 2014)
    T = len(actual_returns)

    # Variance of the Sharpe ratio estimate
    sharpe_var = (1 - skew * actual_sharpe + (kurtosis - 1)/4 * actual_sharpe**2) / T

    if sharpe_var <= 0 or np.isnan(sharpe_var):
        dsr = 0.0
    else:
        # P(SR_actual > Expected_Max_SR)
        dsr_stat = (actual_sharpe - expected_max_sharpe) / np.sqrt(sharpe_var)
        dsr = stats.norm.cdf(dsr_stat)

    # 2. Probability of Backtest Overfitting (PBO)
    # A simpler PBO proxy: what percentage of trials performed better than actual out-of-sample?
    # In a full CSCV (Combinatorially Symmetric Cross Validation) this would be more rigorous.
    # We will use rank-based logic on the out-of-sample sets.
    # For this simplified proxy, we measure how often trial sharpes exceed a threshold.

    pbo = np.sum(np.array(trial_sharpes) > actual_sharpe) / N if N > 0 else 0.0

    return dsr, pbo

def generate_mock_trials(base_returns: pd.Series, num_trials: int = 50) -> list:
    """Generate mock backtest trials for demonstration."""
    trials = []
    for _ in range(num_trials):
        # Add random noise to simulate different hyperparameter configurations
        noise = np.random.normal(0, base_returns.std(), len(base_returns))
        trial_ret = base_returns + noise
        trials.append(trial_ret)
    return trials

if __name__ == "__main__":
    # Test metrics with dummy data
    np.random.seed(42)
    dates = pd.date_range(start='1/1/2020', periods=1000, freq='h')

    actual_returns = pd.Series(np.random.normal(0.0001, 0.01, 1000), index=dates)
    trials = generate_mock_trials(actual_returns, 50)

    dsr, pbo = calculate_pbo_and_dsr(trials, actual_returns)
    sharpe = calculate_sharpe(actual_returns)

    print(f"Sharpe Ratio: {sharpe:.2f}")
    print(f"Deflated Sharpe Ratio (DSR): {dsr:.4f}")
    print(f"Probability of Backtest Overfitting (PBO proxy): {pbo:.4f}")
