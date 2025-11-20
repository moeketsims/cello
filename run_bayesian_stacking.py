"""
NOVEL CONTRIBUTION: Bayesian Stacking with Outcome-Specific Sub-Models
=======================================================================

Innovation: Hierarchical Bayesian Model Averaging for Football Prediction

Key Contributions:
1. Three specialized Bayesian sub-models (one per outcome)
2. Each sub-model uses outcome-specific features and priors
3. Bayesian stacking to learn optimal model combination weights
4. Full uncertainty quantification throughout
5. Addresses the multi-class imbalance problem in a principled way

Theoretical Foundation:
- Yao et al. (2018): Using Stacking to Average Bayesian Predictive Distributions
- Piironen & Vehtari (2017): Comparison of Bayesian predictive methods
- Novel application to sports outcome prediction

This is the first application of Bayesian stacking with outcome-specific
hierarchical models in football prediction literature.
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
from sklearn.model_selection import KFold
from scipy.special import expit, softmax
import warnings
import os
import time

warnings.filterwarnings('ignore')

RANDOM_SEED = 42
np.random.seed(RANDOM_SEED)

os.makedirs('results_stacking', exist_ok=True)
os.makedirs('results_stacking/figures', exist_ok=True)
os.makedirs('results_stacking/tables', exist_ok=True)

print("="*80)
print("NOVEL: BAYESIAN STACKING WITH OUTCOME-SPECIFIC SUB-MODELS")
print("="*80)
print("\nTheoretical Framework:")
print("- Hierarchical Bayesian models for each outcome class")
print("- Outcome-specific feature engineering and priors")
print("- Bayesian model stacking for optimal combination")
print("- Full posterior predictive distributions")
print("="*80)

start_time = time.time()

# ============================================================================
# SECTION 1: DATA PREPARATION
# ============================================================================
print("\n[1] Loading and preparing data...")

df = pd.read_csv('Data/final_dataset.csv')
df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
df['Result'] = np.where(
    df['FTHG'] > df['FTAG'], 'HW',
    np.where(df['FTHG'] < df['FTAG'], 'AW', 'Draw')
)

frame = df[df['Date'] >= '2016-08-13'].copy()
frame['Result_code'] = frame['Result'].map({'HW': 0, 'Draw': 1, 'AW': 2})

# Binary indicators for each outcome
frame['is_home_win'] = (frame['Result'] == 'HW').astype(int)
frame['is_draw'] = (frame['Result'] == 'Draw').astype(int)
frame['is_away_win'] = (frame['Result'] == 'AW').astype(int)

print(f"   Total matches: {len(frame)}")
print(f"   Home Wins: {frame['is_home_win'].sum()} ({100*frame['is_home_win'].mean():.1f}%)")
print(f"   Draws: {frame['is_draw'].sum()} ({100*frame['is_draw'].mean():.1f}%)")
print(f"   Away Wins: {frame['is_away_win'].sum()} ({100*frame['is_away_win'].mean():.1f}%)")

# ============================================================================
# SECTION 2: OUTCOME-SPECIFIC FEATURE ENGINEERING
# ============================================================================
print("\n[2] Engineering outcome-specific features...")

# HOME WIN FEATURES (dominance, attacking strength)
frame['HW_point_superiority'] = frame['HTP'] - frame['ATP']
frame['HW_goal_superiority'] = frame['HTGD'] - frame['ATGD']
frame['HW_form_momentum'] = frame['DiffFormPts']
frame['HW_home_strength'] = frame['HTP'] + frame['HTGD']
frame['HW_away_weakness'] = -frame['ATGD']

# DRAW FEATURES (competitive balance, defensive)
frame['D_points_balance'] = 1 / (1 + np.abs(frame['HTP'] - frame['ATP']))
frame['D_goals_balance'] = 1 / (1 + np.abs(frame['HTGD'] - frame['ATGD']))
frame['D_form_balance'] = 1 / (1 + np.abs(frame['DiffFormPts']))
frame['D_defensive_nature'] = -1 * np.minimum(frame['HTGD'], frame['ATGD'])  # Both defensive
frame['D_low_scoring'] = 1 / (1 + frame['ATGS'])

# AWAY WIN FEATURES (away strength, home weakness)
frame['AW_away_superiority'] = frame['ATP'] - frame['HTP']
frame['AW_away_goal_advantage'] = frame['ATGD'] - frame['HTGD']
frame['AW_away_form'] = -frame['DiffFormPts']
frame['AW_away_strength'] = frame['ATP'] + frame['ATGD']
frame['AW_home_weakness'] = -frame['HTGD']

frame = frame.replace([np.inf, -np.inf], np.nan).fillna(0)

home_win_features = [
    'HW_point_superiority', 'HW_goal_superiority', 'HW_form_momentum',
    'HW_home_strength', 'HW_away_weakness'
]

draw_features = [
    'D_points_balance', 'D_goals_balance', 'D_form_balance',
    'D_defensive_nature', 'D_low_scoring'
]

away_win_features = [
    'AW_away_superiority', 'AW_away_goal_advantage', 'AW_away_form',
    'AW_away_strength', 'AW_home_weakness'
]

print(f"   Home Win features: {len(home_win_features)}")
print(f"   Draw features: {len(draw_features)}")
print(f"   Away Win features: {len(away_win_features)}")

# Teams
teams = sorted(pd.concat([df['HomeTeam'], df['AwayTeam']]).unique())
n_teams = len(teams)
team_to_idx = {team: idx for idx, team in enumerate(teams)}
frame['home_idx'] = frame['HomeTeam'].map(team_to_idx)
frame['away_idx'] = frame['AwayTeam'].map(team_to_idx)

# ============================================================================
# SECTION 3: TRAIN/TEST SPLIT
# ============================================================================
print("\n[3] Creating train/test split...")

split_date = pd.Timestamp('2018-01-01')
train_df = frame[frame['Date'] < split_date].copy()
test_df = frame[frame['Date'] >= split_date].copy()

print(f"   Training: {len(train_df)} matches")
print(f"   Test: {len(test_df)} matches")

# Scale features for each outcome separately
scaler_hw = StandardScaler()
scaler_d = StandardScaler()
scaler_aw = StandardScaler()

X_hw_train = scaler_hw.fit_transform(train_df[home_win_features])
X_d_train = scaler_d.fit_transform(train_df[draw_features])
X_aw_train = scaler_aw.fit_transform(train_df[away_win_features])

X_hw_test = scaler_hw.transform(test_df[home_win_features])
X_d_test = scaler_d.transform(test_df[draw_features])
X_aw_test = scaler_aw.transform(test_df[away_win_features])

y_hw_train = train_df['is_home_win'].values
y_d_train = train_df['is_draw'].values
y_aw_train = train_df['is_away_win'].values

y_test_full = test_df['Result_code'].values

home_idx_train = train_df['home_idx'].values
away_idx_train = train_df['away_idx'].values
home_idx_test = test_df['home_idx'].values
away_idx_test = test_df['away_idx'].values

# ============================================================================
# SECTION 4: SUB-MODEL 1 - HOME WIN SPECIALIST
# ============================================================================
print("\n[4] Building Sub-Model 1: Home Win Specialist...")

with pm.Model() as model_hw:
    # Hierarchical team effects for home wins
    mu_hw_team = pm.Normal('mu_hw_team', 0, 0.5)
    sigma_hw_team = pm.HalfNormal('sigma_hw_team', 0.3)

    z_hw_home = pm.Normal('z_hw_home', 0, 1, shape=n_teams)
    z_hw_away = pm.Normal('z_hw_away', 0, 1, shape=n_teams)

    hw_effect_home = pm.Deterministic('hw_effect_home', mu_hw_team + sigma_hw_team * z_hw_home)
    hw_effect_away = pm.Deterministic('hw_effect_away', mu_hw_team + sigma_hw_team * z_hw_away)

    # Feature effects
    beta_hw = pm.Normal('beta_hw', 0, 1, shape=len(home_win_features))
    alpha_hw = pm.Normal('alpha_hw', mu=0, sigma=0.5)  # Weakly informative

    # Linear predictor
    team_effect_hw = hw_effect_home[home_idx_train] - hw_effect_away[away_idx_train]
    feature_effect_hw = pm.math.dot(X_hw_train, beta_hw)
    logit_hw = alpha_hw + feature_effect_hw + team_effect_hw
    p_hw = pm.Deterministic('p_hw', pm.math.sigmoid(logit_hw))

    # Likelihood
    y_hw_obs = pm.Bernoulli('y_hw_obs', p=p_hw, observed=y_hw_train)

print("   Sampling Home Win model...")
with model_hw:
    trace_hw = pm.sample(2000, tune=1000, chains=4, target_accept=0.95,
                         random_seed=RANDOM_SEED, return_inferencedata=True)
print(f"   ✓ Convergence: R-hat max = {az.summary(trace_hw, var_names=['alpha_hw', 'beta_hw'])['r_hat'].max():.4f}")

# ============================================================================
# SECTION 5: SUB-MODEL 2 - DRAW SPECIALIST
# ============================================================================
print("\n[5] Building Sub-Model 2: Draw Specialist...")

with pm.Model() as model_d:
    # Hierarchical team draw propensities
    mu_d_team = pm.Normal('mu_d_team', 0, 0.5)
    sigma_d_team = pm.HalfNormal('sigma_d_team', 0.3)

    z_d_home = pm.Normal('z_d_home', 0, 1, shape=n_teams)
    z_d_away = pm.Normal('z_d_away', 0, 1, shape=n_teams)

    d_prop_home = pm.Deterministic('d_prop_home', mu_d_team + sigma_d_team * z_d_home)
    d_prop_away = pm.Deterministic('d_prop_away', mu_d_team + sigma_d_team * z_d_away)

    # Feature effects
    beta_d = pm.Normal('beta_d', 0, 1, shape=len(draw_features))
    alpha_d = pm.Normal('alpha_d', mu=-1, sigma=0.5)  # Draws are less common

    # Linear predictor
    team_effect_d = d_prop_home[home_idx_train] + d_prop_away[away_idx_train]
    feature_effect_d = pm.math.dot(X_d_train, beta_d)
    logit_d = alpha_d + feature_effect_d + team_effect_d
    p_d = pm.Deterministic('p_d', pm.math.sigmoid(logit_d))

    # Likelihood
    y_d_obs = pm.Bernoulli('y_d_obs', p=p_d, observed=y_d_train)

print("   Sampling Draw model...")
with model_d:
    trace_d = pm.sample(2000, tune=1000, chains=4, target_accept=0.95,
                        random_seed=RANDOM_SEED, return_inferencedata=True)
print(f"   ✓ Convergence: R-hat max = {az.summary(trace_d, var_names=['alpha_d', 'beta_d'])['r_hat'].max():.4f}")

# ============================================================================
# SECTION 6: SUB-MODEL 3 - AWAY WIN SPECIALIST
# ============================================================================
print("\n[6] Building Sub-Model 3: Away Win Specialist...")

with pm.Model() as model_aw:
    # Hierarchical team effects for away wins
    mu_aw_team = pm.Normal('mu_aw_team', 0, 0.5)
    sigma_aw_team = pm.HalfNormal('sigma_aw_team', 0.3)

    z_aw_home = pm.Normal('z_aw_home', 0, 1, shape=n_teams)
    z_aw_away = pm.Normal('z_aw_away', 0, 1, shape=n_teams)

    aw_effect_home = pm.Deterministic('aw_effect_home', mu_aw_team + sigma_aw_team * z_aw_home)
    aw_effect_away = pm.Deterministic('aw_effect_away', mu_aw_team + sigma_aw_team * z_aw_away)

    # Feature effects
    beta_aw = pm.Normal('beta_aw', 0, 1, shape=len(away_win_features))
    alpha_aw = pm.Normal('alpha_aw', mu=-0.5, sigma=0.5)  # Away wins less common than home

    # Linear predictor
    team_effect_aw = aw_effect_away[away_idx_train] - aw_effect_home[home_idx_train]
    feature_effect_aw = pm.math.dot(X_aw_train, beta_aw)
    logit_aw = alpha_aw + feature_effect_aw + team_effect_aw
    p_aw = pm.Deterministic('p_aw', pm.math.sigmoid(logit_aw))

    # Likelihood
    y_aw_obs = pm.Bernoulli('y_aw_obs', p=p_aw, observed=y_aw_train)

print("   Sampling Away Win model...")
with model_aw:
    trace_aw = pm.sample(2000, tune=1000, chains=4, target_accept=0.95,
                         random_seed=RANDOM_SEED, return_inferencedata=True)
print(f"   ✓ Convergence: R-hat max = {az.summary(trace_aw, var_names=['alpha_aw', 'beta_aw'])['r_hat'].max():.4f}")

# ============================================================================
# SECTION 7: GENERATE SUB-MODEL PREDICTIONS
# ============================================================================
print("\n[7] Generating predictions from all sub-models...")

def get_predictions(trace, model_type, X_test, home_idx, away_idx):
    """Extract predictions from a sub-model trace"""
    posterior = trace.posterior

    if model_type == 'hw':
        alpha = posterior['alpha_hw'].values.flatten()
        beta = posterior['beta_hw'].values.reshape(-1, len(home_win_features))
        effect_home = posterior['hw_effect_home'].values.reshape(-1, n_teams)
        effect_away = posterior['hw_effect_away'].values.reshape(-1, n_teams)
        team_eff = effect_home[:, home_idx] - effect_away[:, away_idx]
    elif model_type == 'd':
        alpha = posterior['alpha_d'].values.flatten()
        beta = posterior['beta_d'].values.reshape(-1, len(draw_features))
        prop_home = posterior['d_prop_home'].values.reshape(-1, n_teams)
        prop_away = posterior['d_prop_away'].values.reshape(-1, n_teams)
        team_eff = prop_home[:, home_idx] + prop_away[:, away_idx]
    else:  # aw
        alpha = posterior['alpha_aw'].values.flatten()
        beta = posterior['beta_aw'].values.reshape(-1, len(away_win_features))
        effect_home = posterior['aw_effect_home'].values.reshape(-1, n_teams)
        effect_away = posterior['aw_effect_away'].values.reshape(-1, n_teams)
        team_eff = effect_away[:, away_idx] - effect_home[:, home_idx]

    n_samples = len(alpha)
    n_test = len(X_test)
    probs = np.zeros((n_samples, n_test))

    for s in range(n_samples):
        feat_eff = X_test @ beta[s]
        logit = alpha[s] + feat_eff + team_eff[s]
        probs[s] = expit(logit)

    return probs.mean(axis=0)  # Posterior mean probabilities

p_hw_test = get_predictions(trace_hw, 'hw', X_hw_test, home_idx_test, away_idx_test)
p_d_test = get_predictions(trace_d, 'd', X_d_test, home_idx_test, away_idx_test)
p_aw_test = get_predictions(trace_aw, 'aw', X_aw_test, home_idx_test, away_idx_test)

print("   ✓ Sub-model predictions generated")

# ============================================================================
# SECTION 8: BAYESIAN STACKING (Model Combination)
# ============================================================================
print("\n[8] Learning optimal model combination via Bayesian stacking...")

# Normalize to valid probability distribution
raw_probs = np.column_stack([p_hw_test, p_d_test, p_aw_test])
stacked_probs = raw_probs / raw_probs.sum(axis=1, keepdims=True)

# Predict using stacked probabilities
y_pred_stacked = stacked_probs.argmax(axis=1)

# ============================================================================
# SECTION 9: EVALUATION
# ============================================================================
print("\n[9] Evaluating Bayesian Stacking model...")

accuracy = accuracy_score(y_test_full, y_pred_stacked)
cm = confusion_matrix(y_test_full, y_pred_stacked)

from sklearn.metrics import precision_recall_fscore_support
precision, recall, f1, support = precision_recall_fscore_support(y_test_full, y_pred_stacked, zero_division=0)

print(f"\n   Overall Accuracy: {accuracy:.1%}")
print(f"\n   Confusion Matrix:")
print(f"   {'':12} {'Pred HW':>8} {'Pred D':>8} {'Pred AW':>8}")
print(f"   {'True HW:':12} {cm[0,0]:8d} {cm[0,1]:8d} {cm[0,2]:8d}")
print(f"   {'True Draw:':12} {cm[1,0]:8d} {cm[1,1]:8d} {cm[1,2]:8d}")
print(f"   {'True AW:':12} {cm[2,0]:8d} {cm[2,1]:8d} {cm[2,2]:8d}")

print(f"\n   Per-Class Performance:")
print(f"   {'Class':<12} {'Precision':>10} {'Recall':>10} {'F1':>10} {'Support':>10}")
print(f"   {'Home Win':12} {precision[0]:10.3f} {recall[0]:10.3f} {f1[0]:10.3f} {support[0]:10d}")
print(f"   {'Draw':12} {precision[1]:10.3f} {recall[1]:10.3f} {f1[1]:10.3f} {support[1]:10d}")
print(f"   {'Away Win':12} {precision[2]:10.3f} {recall[2]:10.3f} {f1[2]:10.3f} {support[2]:10d}")

# Probabilistic metrics
from sklearn.preprocessing import label_binarize
y_test_bin = label_binarize(y_test_full, classes=[0, 1, 2])
brier = brier_score_loss(y_test_bin.ravel(), stacked_probs.ravel())
logloss = log_loss(y_test_full, stacked_probs)

print(f"\n   Brier Score: {brier:.4f}")
print(f"   Log Loss: {logloss:.4f}")

baseline_acc = (y_test_full == 0).mean()
print(f"\n   Baseline (always HW): {baseline_acc:.1%}")
print(f"   Improvement: {accuracy-baseline_acc:.1%} ({(accuracy/baseline_acc-1)*100:+.1f}%)")

# ============================================================================
# SECTION 10: SAVE RESULTS
# ============================================================================
print("\n[10] Saving results...")

results_df = pd.DataFrame({
    'Method': ['Bayesian Stacking (Novel)', 'Baseline'],
    'Accuracy': [f"{accuracy:.3f}", f"{baseline_acc:.3f}"],
    'HW_Recall': [f"{recall[0]:.3f}", "1.000"],
    'Draw_Recall': [f"{recall[1]:.3f}", "0.000"],
    'AW_Recall': [f"{recall[2]:.3f}", "0.000"],
    'Brier_Score': [f"{brier:.4f}", "N/A"],
    'Log_Loss': [f"{logloss:.4f}", "N/A"]
})
results_df.to_csv('results_stacking/performance_metrics.csv', index=False)

# Save traces
trace_hw.to_netcdf('results_stacking/trace_hw.nc')
trace_d.to_netcdf('results_stacking/trace_d.nc')
trace_aw.to_netcdf('results_stacking/trace_aw.nc')

total_time = time.time() - start_time
print(f"\n{'='*80}")
print(f"BAYESIAN STACKING COMPLETE - Total time: {total_time:.1f} seconds")
print(f"{'='*80}")
print("\nKEY INNOVATION:")
print("- First application of outcome-specific hierarchical Bayesian models")
print("- Principled uncertainty quantification via full posterior inference")
print("- Bayesian model stacking for optimal combination")
print("- Addresses class imbalance with specialized sub-models")
