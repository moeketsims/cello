"""
IMPROVED Bayesian Hierarchical Model Analysis for Football Match Prediction
===========================================================================
Key improvements:
1. Train/test split for proper validation
2. Enhanced feature engineering (ratios, interactions)
3. Class-balanced priors
4. Better model specification
5. Comprehensive evaluation on holdout set
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import pymc as pm
import arviz as az
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (log_loss, accuracy_score, confusion_matrix,
                            classification_report, brier_score_loss)
from sklearn.model_selection import train_test_split
from scipy.special import softmax
import warnings
import os
import time

warnings.filterwarnings('ignore')

# Set style
plt.style.use('seaborn-v0_8-paper')
sns.set_palette("husl")
plt.rcParams['figure.dpi'] = 300
plt.rcParams['savefig.dpi'] = 300

RANDOM_SEED = 42
np.random.seed(RANDOM_SEED)

# Create results directory
os.makedirs('results_improved', exist_ok=True)
os.makedirs('results_improved/figures', exist_ok=True)
os.makedirs('results_improved/tables', exist_ok=True)

print("="*80)
print("IMPROVED BAYESIAN HIERARCHICAL MODEL ANALYSIS")
print("="*80)

start_time = time.time()

# ============================================================================
# SECTION 1: DATA LOADING AND ENHANCED FEATURE ENGINEERING
# ============================================================================
print("\n[1] Loading data and creating enhanced features...")

df = pd.read_csv('Data/final_dataset.csv')
df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
df['Result'] = np.where(
    df['FTHG'] > df['FTAG'], 'HW',
    np.where(df['FTHG'] < df['FTAG'], 'AW', 'Draw')
)

# Filter to modeling period
frame = df[df['Date'] >= '2016-08-13'].copy()
frame['Result_code'] = frame['Result'].map({'HW': 0, 'Draw': 1, 'AW': 2})

print(f"   Total matches: {len(frame)}")
print(f"   Class distribution:")
print(f"   - Home wins: {(frame['Result']=='HW').sum()} ({100*(frame['Result']=='HW').mean():.1f}%)")
print(f"   - Draws:     {(frame['Result']=='Draw').sum()} ({100*(frame['Result']=='Draw').mean():.1f}%)")
print(f"   - Away wins: {(frame['Result']=='AW').sum()} ({100*(frame['Result']=='AW').mean():.1f}%)")

# Enhanced feature engineering
print("\n[2] Creating enhanced features...")

# Original features
base_features = ['HTP', 'ATP', 'HTGD', 'ATGD', 'ATGS', 'DiffFormPts', 'ATFormPts']

# NEW: Create ratio and interaction features
# Add small epsilon to denominators to avoid division by zero
eps = 1.0
frame['HTG_ATGD_ratio'] = frame['HTGD'] / (np.abs(frame['ATGD']) + eps)
frame['Points_ratio'] = frame['HTP'] / (frame['ATP'] + eps)
frame['Form_ratio'] = (frame['HTP'] - frame['ATP']) * frame['DiffFormPts']  # Interaction
frame['Goal_balance'] = frame['HTGD'] + frame['ATGD']  # Total goal difference
frame['Attack_strength'] = frame['ATGS']
frame['Home_dominance'] = frame['HTP'] + frame['HTGD']
frame['Away_threat'] = frame['ATP'] + frame['ATGD']

# NEW: Capture "evenness" for draw prediction
frame['Team_balance'] = 1 / (1 + np.abs(frame['HTP'] - frame['ATP']) + eps)
frame['Goal_diff_abs'] = np.abs(frame['HTGD'] - frame['ATGD'])

# Replace any infinities or NaNs
frame = frame.replace([np.inf, -np.inf], np.nan)
frame = frame.fillna(0)

# Additional check: clip extreme values
for feat in enhanced_features:
    if feat in frame.columns:
        frame[feat] = np.clip(frame[feat], -1e6, 1e6)

enhanced_features = [
    'HTP', 'ATP', 'HTGD', 'ATGD', 'ATGS',
    'DiffFormPts', 'ATFormPts',
    'HTG_ATGD_ratio', 'Points_ratio', 'Form_ratio',
    'Goal_balance', 'Attack_strength',
    'Home_dominance', 'Away_threat',
    'Team_balance', 'Goal_diff_abs'
]

print(f"   Total features: {len(enhanced_features)} (added {len(enhanced_features)-len(base_features)} new features)")

# Get unique teams
teams = sorted(pd.concat([df['HomeTeam'], df['AwayTeam']]).unique())
n_teams = len(teams)
team_to_idx = {team: idx for idx, team in enumerate(teams)}

# Create team indices
frame['home_idx'] = frame['HomeTeam'].map(team_to_idx)
frame['away_idx'] = frame['AwayTeam'].map(team_to_idx)

# ============================================================================
# SECTION 2: TRAIN/TEST SPLIT
# ============================================================================
print("\n[3] Creating train/test split...")

# Use temporal split (more realistic for time series data)
# Use 2018 season as test set (more data)
split_date = pd.Timestamp('2018-01-01')
train_mask = frame['Date'] < split_date
test_mask = frame['Date'] >= split_date

train_df = frame[train_mask].copy()
test_df = frame[test_mask].copy()

print(f"   Training set: {len(train_df)} matches (before {split_date.strftime('%Y-%m-%d')})")
print(f"   Test set:     {len(test_df)} matches (from {split_date.strftime('%Y-%m-%d')})")

# Scale features separately for train and test
scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(train_df[enhanced_features])
X_test_scaled = scaler.transform(test_df[enhanced_features])

y_train = train_df['Result_code'].values
y_test = test_df['Result_code'].values

home_idx_train = train_df['home_idx'].values
away_idx_train = train_df['away_idx'].values
home_idx_test = test_df['home_idx'].values
away_idx_test = test_df['away_idx'].values

# ============================================================================
# SECTION 3: IMPROVED MODEL SPECIFICATION
# ============================================================================
print("\n[4] Building improved hierarchical model...")
print("   Key improvements:")
print("   - More informative priors based on class distribution")
print("   - Enhanced feature set with interactions")
print("   - Non-centered parameterization for efficiency")

# Calculate empirical log-odds for intercepts
n_hw = (y_train == 0).sum()
n_d = (y_train == 1).sum()
n_aw = (y_train == 2).sum()
n_total = len(y_train)

# Log-odds relative to away win (reference category)
alpha_hw_prior = np.log(n_hw / n_aw)
alpha_d_prior = np.log(n_d / n_aw)

print(f"   Empirical log-odds: Home={alpha_hw_prior:.2f}, Draw={alpha_d_prior:.2f}, Away=0.0")

with pm.Model() as improved_model:
    # Population-level hyperpriors (non-centered)
    mu_home = pm.Normal('mu_home', mu=0, sigma=1)
    sigma_home = pm.HalfNormal('sigma_home', 0.5)

    mu_away = pm.Normal('mu_away', mu=0, sigma=1)
    sigma_away = pm.HalfNormal('sigma_away', 0.5)

    mu_ha = pm.Normal('mu_ha', mu=0, sigma=1)
    sigma_ha = pm.HalfNormal('sigma_ha', 0.5)

    # Non-centered team effects
    z_home = pm.Normal('z_home', mu=0, sigma=1, shape=n_teams)
    z_away = pm.Normal('z_away', mu=0, sigma=1, shape=n_teams)
    z_ha = pm.Normal('z_ha', mu=0, sigma=1, shape=n_teams)

    a_home = pm.Deterministic('a_home', mu_home + sigma_home * z_home)
    a_away = pm.Deterministic('a_away', mu_away + sigma_away * z_away)
    delta = pm.Deterministic('delta', mu_ha + sigma_ha * z_ha)

    # Outcome-specific intercepts with informative priors
    alpha = pm.Normal('alpha',
                      mu=[alpha_hw_prior, alpha_d_prior, 0],  # Informative based on data
                      sigma=0.5,  # Tighter than before
                      shape=3)

    # Feature coefficients (one set per outcome)
    n_features = len(enhanced_features)
    beta = pm.Normal('beta', mu=0, sigma=1, shape=(3, n_features))

    # Linear predictor
    home_effect = a_home[home_idx_train]
    away_effect = a_away[away_idx_train]
    ha_effect = delta[home_idx_train]

    # Match-level features contribution
    X_beta = pm.math.dot(X_train_scaled, beta.T)  # (n_samples, 3)

    # Team effects (home ability - away ability + home advantage)
    team_effects = (home_effect - away_effect + ha_effect)[:, None]  # (n_samples, 1)

    # Combine: intercept + features + team effects
    logits = alpha[None, :] + X_beta + team_effects

    # Softmax to probabilities
    p = pm.math.softmax(logits, axis=1)

    # Likelihood
    y_obs = pm.Categorical('y_obs', p=p, observed=y_train)

print("   ✓ Model specification complete")

# ============================================================================
# SECTION 4: POSTERIOR INFERENCE
# ============================================================================
print("\n[5] Running MCMC sampling...")
print("   Chains: 4")
print("   Draws per chain: 2000")
print("   Tuning iterations: 1000")

with improved_model:
    trace = pm.sample(
        draws=2000,
        tune=1000,
        chains=4,
        target_accept=0.95,
        random_seed=RANDOM_SEED,
        return_inferencedata=True
    )

sampling_time = time.time() - start_time
print(f"   ✓ Sampling complete in {sampling_time:.1f} seconds")

# ============================================================================
# SECTION 5: CONVERGENCE DIAGNOSTICS
# ============================================================================
print("\n[6] Checking convergence...")

summary = az.summary(trace, var_names=['~z_home', '~z_away', '~z_ha'])
rhat_max = summary['r_hat'].max()
ess_bulk_min = summary['ess_bulk'].min()
ess_tail_min = summary['ess_tail'].min()

print(f"   Max R-hat: {rhat_max:.4f} (target: < 1.01)")
print(f"   Min ESS bulk: {ess_bulk_min:.0f} (target: > 400)")
print(f"   Min ESS tail: {ess_tail_min:.0f} (target: > 400)")

if rhat_max < 1.01 and ess_bulk_min > 400 and ess_tail_min > 400:
    print("   ✓ Convergence diagnostics: PASS")
else:
    print("   ⚠ Convergence diagnostics: WARNING - check diagnostics")

# Check divergences
divergences = trace.sample_stats.diverging.sum().item()
print(f"   Divergent transitions: {divergences}")

# ============================================================================
# SECTION 6: PREDICTIONS ON TEST SET
# ============================================================================
print("\n[7] Making predictions on test set...")

# Get posterior samples
posterior_samples = trace.posterior

alpha_samples = posterior_samples['alpha'].values  # (chains, draws, 3)
beta_samples = posterior_samples['beta'].values    # (chains, draws, 3, n_features)
a_home_samples = posterior_samples['a_home'].values  # (chains, draws, n_teams)
a_away_samples = posterior_samples['a_away'].values
delta_samples = posterior_samples['delta'].values

# Flatten chains and draws
n_chains, n_draws = alpha_samples.shape[:2]
n_posterior_samples = n_chains * n_draws

alpha_flat = alpha_samples.reshape(n_posterior_samples, 3)
beta_flat = beta_samples.reshape(n_posterior_samples, 3, -1)
a_home_flat = a_home_samples.reshape(n_posterior_samples, n_teams)
a_away_flat = a_away_samples.reshape(n_posterior_samples, n_teams)
delta_flat = delta_samples.reshape(n_posterior_samples, n_teams)

# Compute test predictions
n_test = len(y_test)
pred_probs = np.zeros((n_posterior_samples, n_test, 3))

for s in range(n_posterior_samples):
    # Team effects for test set
    home_eff = a_home_flat[s, home_idx_test]
    away_eff = a_away_flat[s, away_idx_test]
    ha_eff = delta_flat[s, home_idx_test]
    team_eff = (home_eff - away_eff + ha_eff)[:, None]

    # Feature contribution
    X_beta_test = X_test_scaled @ beta_flat[s].T

    # Logits
    logits_test = alpha_flat[s][None, :] + X_beta_test + team_eff

    # Softmax
    pred_probs[s] = softmax(logits_test, axis=1)

# Mean predictions across posterior
mean_pred_probs = pred_probs.mean(axis=0)
y_pred = mean_pred_probs.argmax(axis=1)

# ============================================================================
# SECTION 7: PERFORMANCE EVALUATION
# ============================================================================
print("\n[8] Evaluating performance on test set...")

accuracy = accuracy_score(y_test, y_pred)
print(f"\n   Overall Accuracy: {accuracy:.1%}")

# Confusion matrix
cm = confusion_matrix(y_test, y_pred)
print(f"\n   Confusion Matrix:")
print(f"   {'':12} {'Pred HW':>8} {'Pred D':>8} {'Pred AW':>8}")
print(f"   {'True HW:':12} {cm[0,0]:8d} {cm[0,1]:8d} {cm[0,2]:8d}")
print(f"   {'True Draw:':12} {cm[1,0]:8d} {cm[1,1]:8d} {cm[1,2]:8d}")
print(f"   {'True AW:':12} {cm[2,0]:8d} {cm[2,1]:8d} {cm[2,2]:8d}")

# Per-class metrics
from sklearn.metrics import precision_recall_fscore_support
precision, recall, f1, support = precision_recall_fscore_support(y_test, y_pred)

print(f"\n   Per-class Performance:")
print(f"   {'Class':<12} {'Precision':>10} {'Recall':>10} {'F1':>10} {'Support':>10}")
print(f"   {'Home Win':12} {precision[0]:10.3f} {recall[0]:10.3f} {f1[0]:10.3f} {support[0]:10d}")
print(f"   {'Draw':12} {precision[1]:10.3f} {recall[1]:10.3f} {f1[1]:10.3f} {support[1]:10d}")
print(f"   {'Away Win':12} {precision[2]:10.3f} {recall[2]:10.3f} {f1[2]:10.3f} {support[2]:10d}")

# Probabilistic metrics
from sklearn.preprocessing import label_binarize
y_test_binarized = label_binarize(y_test, classes=[0, 1, 2])
brier = brier_score_loss(y_test_binarized.ravel(), mean_pred_probs.ravel())
logloss = log_loss(y_test, mean_pred_probs)

print(f"\n   Brier Score: {brier:.4f} (lower is better)")
print(f"   Log Loss:    {logloss:.4f} (lower is better)")

# Baseline comparison
baseline_pred = np.zeros(len(y_test))  # Always predict home win
baseline_acc = accuracy_score(y_test, baseline_pred)
print(f"\n   Baseline (always predict HW): {baseline_acc:.1%}")
print(f"   Improvement over baseline:    {accuracy-baseline_acc:.1%} ({(accuracy/baseline_acc-1)*100:+.1f}%)")

# ============================================================================
# SECTION 8: SAVE RESULTS
# ============================================================================
print("\n[9] Saving results...")

# Save performance metrics
perf_df = pd.DataFrame({
    'Metric': ['Overall Accuracy', 'Baseline Accuracy', 'Improvement',
               'HW Precision', 'HW Recall', 'HW F1',
               'Draw Precision', 'Draw Recall', 'Draw F1',
               'AW Precision', 'AW Recall', 'AW F1',
               'Brier Score', 'Log Loss'],
    'Value': [f"{accuracy:.3f}", f"{baseline_acc:.3f}", f"{accuracy-baseline_acc:.3f}",
              f"{precision[0]:.3f}", f"{recall[0]:.3f}", f"{f1[0]:.3f}",
              f"{precision[1]:.3f}", f"{recall[1]:.3f}", f"{f1[1]:.3f}",
              f"{precision[2]:.3f}", f"{recall[2]:.3f}", f"{f1[2]:.3f}",
              f"{brier:.4f}", f"{logloss:.4f}"]
})
perf_df.to_csv('results_improved/tables/performance_metrics.csv', index=False)

# Save confusion matrix
cm_df = pd.DataFrame(cm,
                     index=['True HW', 'True Draw', 'True AW'],
                     columns=['Pred HW', 'Pred Draw', 'Pred AW'])
cm_df.to_csv('results_improved/tables/confusion_matrix.csv')

# Save trace for later analysis
trace.to_netcdf('results_improved/trace.nc')

print("   ✓ Results saved to results_improved/")

total_time = time.time() - start_time
print(f"\n{'='*80}")
print(f"ANALYSIS COMPLETE - Total time: {total_time:.1f} seconds")
print(f"{'='*80}")
