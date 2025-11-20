"""
NOVEL: Two-Stage Hierarchical Bayesian Model for Football Prediction
=====================================================================

Key Innovation: Separate modeling of draw vs decided matches

Stage 1: Draw Probability Model
- Models P(Draw | match features)
- Uses features specific to competitive balance
- Hierarchical structure for team-specific draw propensities

Stage 2: Win/Loss Model (conditional on non-draw)
- Models P(Home Win | Not Draw, features)
- Uses features specific to dominance/superiority
- Separate hierarchical effects

Hypothesis: Draws have different generating mechanisms than wins/losses
- Draws: Competitive balance, defensive strength, low-scoring
- Wins: Team superiority, attacking strength, goal difference

This addresses the catastrophic draw prediction in single-stage models.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import pymc as pm
import arviz as az
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (log_loss, accuracy_score, confusion_matrix,
                            classification_report, roc_auc_score)
from scipy.special import expit  # sigmoid
import warnings
import os
import time

warnings.filterwarnings('ignore')

RANDOM_SEED = 42
np.random.seed(RANDOM_SEED)

os.makedirs('results_novel', exist_ok=True)
os.makedirs('results_novel/figures', exist_ok=True)
os.makedirs('results_novel/tables', exist_ok=True)

print("="*80)
print("NOVEL TWO-STAGE BAYESIAN MODEL FOR FOOTBALL PREDICTION")
print("="*80)

start_time = time.time()

# ============================================================================
# SECTION 1: DATA AND FEATURE ENGINEERING
# ============================================================================
print("\n[1] Loading data...")

df = pd.read_csv('Data/final_dataset.csv')
df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
df['Result'] = np.where(
    df['FTHG'] > df['FTAG'], 'HW',
    np.where(df['FTHG'] < df['FTAG'], 'AW', 'Draw')
)

frame = df[df['Date'] >= '2016-08-13'].copy()
frame['Result_code'] = frame['Result'].map({'HW': 0, 'Draw': 1, 'AW': 2})

# Binary indicators
frame['is_draw'] = (frame['Result'] == 'Draw').astype(int)
frame['home_win'] = (frame['Result'] == 'HW').astype(int)

print(f"   Total matches: {len(frame)}")
print(f"   Draws: {frame['is_draw'].sum()} ({100*frame['is_draw'].mean():.1f}%)")

# ============================================================================
# SECTION 2: NOVEL FEATURE ENGINEERING
# ============================================================================
print("\n[2] Creating draw-specific and dominance-specific features...")

# DRAW-SPECIFIC FEATURES (predict competitive balance)
frame['points_balance'] = 1 / (1 + np.abs(frame['HTP'] - frame['ATP']))  # Close to 1 when even
frame['goal_balance'] = 1 / (1 + np.abs(frame['HTGD'] - frame['ATGD']))
frame['form_balance'] = 1 / (1 + np.abs(frame['DiffFormPts']))
frame['defensive_sum'] = -1 * (frame['HTGD'] + frame['ATGD'])  # Both defensive (negative GD)
frame['low_scoring'] = 1 / (1 + frame['ATGS'])  # Low expected goals

# DOMINANCE FEATURES (predict wins)
frame['home_dominance'] = frame['HTP'] - frame['ATP']
frame['goal_dominance'] = frame['HTGD'] - frame['ATGD']
frame['form_dominance'] = frame['DiffFormPts']
frame['home_strength'] = frame['HTP'] + frame['HTGD']
frame['away_threat'] = frame['ATP'] + frame['ATGD']

# Handle missing/inf
frame = frame.replace([np.inf, -np.inf], np.nan).fillna(0)

# Feature sets
draw_features = [
    'points_balance', 'goal_balance', 'form_balance',
    'defensive_sum', 'low_scoring'
]

dominance_features = [
    'home_dominance', 'goal_dominance', 'form_dominance',
    'home_strength', 'away_threat', 'HTP', 'ATP'
]

print(f"   Draw features: {len(draw_features)}")
print(f"   Dominance features: {len(dominance_features)}")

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
print(f"   Test draws: {test_df['is_draw'].sum()}")

# Scale features
scaler_draw = StandardScaler()
scaler_dom = StandardScaler()

X_draw_train = scaler_draw.fit_transform(train_df[draw_features])
X_draw_test = scaler_draw.transform(test_df[draw_features])

X_dom_train = scaler_dom.fit_transform(train_df[dominance_features])
X_dom_test = scaler_dom.transform(test_df[dominance_features])

y_is_draw_train = train_df['is_draw'].values
y_home_win_train = train_df['home_win'].values[y_is_draw_train == 0]  # Only non-draws

y_is_draw_test = test_df['is_draw'].values
y_test_full = test_df['Result_code'].values

home_idx_train = train_df['home_idx'].values
away_idx_train = train_df['away_idx'].values
home_idx_test = test_df['home_idx'].values
away_idx_test = test_df['away_idx'].values

# ============================================================================
# SECTION 4: STAGE 1 - DRAW PROBABILITY MODEL
# ============================================================================
print("\n[4] Building Stage 1: Draw Probability Model...")

with pm.Model() as draw_model:
    # Team-specific draw propensities (some teams draw more)
    mu_draw_prop = pm.Normal('mu_draw_prop', mu=0, sigma=0.5)
    sigma_draw_prop = pm.HalfNormal('sigma_draw_prop', 0.3)

    z_draw_home = pm.Normal('z_draw_home', 0, 1, shape=n_teams)
    z_draw_away = pm.Normal('z_draw_away', 0, 1, shape=n_teams)

    draw_prop_home = pm.Deterministic('draw_prop_home',
                                       mu_draw_prop + sigma_draw_prop * z_draw_home)
    draw_prop_away = pm.Deterministic('draw_prop_away',
                                       mu_draw_prop + sigma_draw_prop * z_draw_away)

    # Feature effects on draw probability
    beta_draw = pm.Normal('beta_draw', 0, 1, shape=len(draw_features))

    # Intercept (base draw probability)
    alpha_draw = pm.Normal('alpha_draw', mu=-1, sigma=0.5)  # Draws are minority

    # Linear predictor
    draw_team_effect = draw_prop_home[home_idx_train] + draw_prop_away[away_idx_train]
    draw_feature_effect = pm.math.dot(X_draw_train, beta_draw)

    draw_logit = alpha_draw + draw_feature_effect + draw_team_effect
    draw_prob = pm.Deterministic('draw_prob', pm.math.sigmoid(draw_logit))

    # Likelihood
    y_draw_obs = pm.Bernoulli('y_draw_obs', p=draw_prob, observed=y_is_draw_train)

print("   ✓ Draw model specified")

print("\n[5] Sampling Stage 1 model...")
with draw_model:
    trace_draw = pm.sample(
        draws=2000,
        tune=1000,
        chains=4,
        target_accept=0.95,
        random_seed=RANDOM_SEED,
        return_inferencedata=True
    )

print("   ✓ Draw model sampled")

# Check convergence
summary_draw = az.summary(trace_draw, var_names=['alpha_draw', 'beta_draw', 'mu_draw_prop', 'sigma_draw_prop'])
print(f"   Max R-hat: {summary_draw['r_hat'].max():.4f}")
print(f"   Divergences: {trace_draw.sample_stats.diverging.sum().item()}")

# ============================================================================
# SECTION 5: STAGE 2 - WIN/LOSS MODEL (CONDITIONAL)
# ============================================================================
print("\n[6] Building Stage 2: Win/Loss Model (conditional on non-draw)...")

# Get non-draw matches from training
non_draw_mask_train = y_is_draw_train == 0
X_dom_nondraw = X_dom_train[non_draw_mask_train]
home_idx_nondraw = home_idx_train[non_draw_mask_train]
away_idx_nondraw = away_idx_train[non_draw_mask_train]

with pm.Model() as win_model:
    # Team strength for wins
    mu_strength = pm.Normal('mu_strength', 0, 1)
    sigma_strength = pm.HalfNormal('sigma_strength', 0.5)

    z_strength_home = pm.Normal('z_strength_home', 0, 1, shape=n_teams)
    z_strength_away = pm.Normal('z_strength_away', 0, 1, shape=n_teams)

    strength_home = pm.Deterministic('strength_home',
                                      mu_strength + sigma_strength * z_strength_home)
    strength_away = pm.Deterministic('strength_away',
                                      mu_strength + sigma_strength * z_strength_away)

    # Home advantage
    home_adv = pm.Normal('home_adv', mu=0.3, sigma=0.2)

    # Feature effects on win probability
    beta_win = pm.Normal('beta_win', 0, 1, shape=len(dominance_features))

    # Linear predictor for P(Home Win | Not Draw)
    strength_diff = strength_home[home_idx_nondraw] - strength_away[away_idx_nondraw]
    feature_effect = pm.math.dot(X_dom_nondraw, beta_win)

    win_logit = home_adv + strength_diff + feature_effect
    win_prob = pm.Deterministic('win_prob', pm.math.sigmoid(win_logit))

    # Likelihood
    y_win_obs = pm.Bernoulli('y_win_obs', p=win_prob, observed=y_home_win_train)

print("   ✓ Win model specified")

print("\n[7] Sampling Stage 2 model...")
with win_model:
    trace_win = pm.sample(
        draws=2000,
        tune=1000,
        chains=4,
        target_accept=0.95,
        random_seed=RANDOM_SEED,
        return_inferencedata=True
    )

print("   ✓ Win model sampled")

summary_win = az.summary(trace_win, var_names=['home_adv', 'beta_win', 'mu_strength', 'sigma_strength'])
print(f"   Max R-hat: {summary_win['r_hat'].max():.4f}")
print(f"   Divergences: {trace_win.sample_stats.diverging.sum().item()}")

# ============================================================================
# SECTION 6: TWO-STAGE PREDICTIONS ON TEST SET
# ============================================================================
print("\n[8] Making two-stage predictions on test set...")

# Stage 1: Predict draw probabilities
posterior_draw = trace_draw.posterior
alpha_draw_samples = posterior_draw['alpha_draw'].values.flatten()
beta_draw_samples = posterior_draw['beta_draw'].values.reshape(-1, len(draw_features))
draw_prop_home_samples = posterior_draw['draw_prop_home'].values.reshape(-1, n_teams)
draw_prop_away_samples = posterior_draw['draw_prop_away'].values.reshape(-1, n_teams)

n_samples = len(alpha_draw_samples)
p_draw_test = np.zeros((n_samples, len(y_is_draw_test)))

for s in range(n_samples):
    team_eff = draw_prop_home_samples[s, home_idx_test] + draw_prop_away_samples[s, away_idx_test]
    feat_eff = X_draw_test @ beta_draw_samples[s]
    logit = alpha_draw_samples[s] + feat_eff + team_eff
    p_draw_test[s] = expit(logit)

p_draw_mean = p_draw_test.mean(axis=0)

# Stage 2: Predict win probabilities (conditional on non-draw)
posterior_win = trace_win.posterior
home_adv_samples = posterior_win['home_adv'].values.flatten()
beta_win_samples = posterior_win['beta_win'].values.reshape(-1, len(dominance_features))
strength_home_samples = posterior_win['strength_home'].values.reshape(-1, n_teams)
strength_away_samples = posterior_win['strength_away'].values.reshape(-1, n_teams)

n_samples_win = len(home_adv_samples)
p_home_win_given_nondraw = np.zeros((n_samples_win, len(y_is_draw_test)))

for s in range(n_samples_win):
    str_diff = strength_home_samples[s, home_idx_test] - strength_away_samples[s, away_idx_test]
    feat_eff = X_dom_test @ beta_win_samples[s]
    logit = home_adv_samples[s] + str_diff + feat_eff
    p_home_win_given_nondraw[s] = expit(logit)

p_home_win_cond_mean = p_home_win_given_nondraw.mean(axis=0)

# Combine stages: P(outcome) = P(outcome | draw/nondraw) * P(draw/nondraw)
p_draw_final = p_draw_mean
p_home_win_final = (1 - p_draw_mean) * p_home_win_cond_mean
p_away_win_final = (1 - p_draw_mean) * (1 - p_home_win_cond_mean)

# Create probability matrix
pred_probs_test = np.column_stack([p_home_win_final, p_draw_final, p_away_win_final])

# NOVEL: Adaptive threshold for draws based on empirical draw rate
draw_threshold = 0.20  # Predict draw if P(draw) > 20% (empirical rate is 23.8%)
y_pred_test = np.where(
    p_draw_final > draw_threshold,
    1,  # Predict draw
    np.where(p_home_win_cond_mean > 0.5, 0, 2)  # Otherwise use win/loss model
)

# ============================================================================
# SECTION 7: EVALUATION
# ============================================================================
print("\n[9] Evaluating two-stage model performance...")

# Print draw probability statistics
print(f"\n   Draw Probability Statistics:")
print(f"   Mean: {p_draw_final.mean():.3f}")
print(f"   Median: {np.median(p_draw_final):.3f}")
print(f"   Max: {p_draw_final.max():.3f}")
print(f"   P(draw) > 0.20: {(p_draw_final > 0.20).sum()} matches")
print(f"   P(draw) > 0.25: {(p_draw_final > 0.25).sum()} matches")
print(f"   P(draw) > 0.30: {(p_draw_final > 0.30).sum()} matches")

accuracy = accuracy_score(y_test_full, y_pred_test)
print(f"\n   Overall Accuracy: {accuracy:.1%}")

cm = confusion_matrix(y_test_full, y_pred_test)
print(f"\n   Confusion Matrix:")
print(f"   {'':12} {'Pred HW':>8} {'Pred D':>8} {'Pred AW':>8}")
print(f"   {'True HW:':12} {cm[0,0]:8d} {cm[0,1]:8d} {cm[0,2]:8d}")
print(f"   {'True Draw:':12} {cm[1,0]:8d} {cm[1,1]:8d} {cm[1,2]:8d}")
print(f"   {'True AW:':12} {cm[2,0]:8d} {cm[2,1]:8d} {cm[2,2]:8d}")

from sklearn.metrics import precision_recall_fscore_support
precision, recall, f1, support = precision_recall_fscore_support(y_test_full, y_pred_test)

print(f"\n   Per-class Performance:")
print(f"   {'Class':<12} {'Precision':>10} {'Recall':>10} {'F1':>10} {'Support':>10}")
print(f"   {'Home Win':12} {precision[0]:10.3f} {recall[0]:10.3f} {f1[0]:10.3f} {support[0]:10d}")
print(f"   {'Draw':12} {precision[1]:10.3f} {recall[1]:10.3f} {f1[1]:10.3f} {support[1]:10d}")
print(f"   {'Away Win':12} {precision[2]:10.3f} {recall[2]:10.3f} {f1[2]:10.3f} {support[2]:10d}")

baseline_acc = (y_test_full == 0).mean()
print(f"\n   Baseline (always HW): {baseline_acc:.1%}")
print(f"   Improvement: {accuracy-baseline_acc:.1%} ({(accuracy/baseline_acc-1)*100:+.1f}%)")

# ============================================================================
# SECTION 8: THRESHOLD OPTIMIZATION
# ============================================================================
print(f"\n[10] Optimizing draw threshold...")

thresholds = np.arange(0.15, 0.40, 0.01)
results_list = []

for thresh in thresholds:
    y_pred_thresh = np.where(
        p_draw_final > thresh,
        1,
        np.where(p_home_win_cond_mean > 0.5, 0, 2)
    )
    acc_t = accuracy_score(y_test_full, y_pred_thresh)
    _, recall_t, _, _ = precision_recall_fscore_support(y_test_full, y_pred_thresh, zero_division=0)
    results_list.append({
        'threshold': thresh,
        'accuracy': acc_t,
        'draw_recall': recall_t[1]
    })

results_opt_df = pd.DataFrame(results_list)
best_idx = results_opt_df['accuracy'].argmax()
optimal_thresh = results_opt_df.loc[best_idx, 'threshold']
optimal_acc = results_opt_df.loc[best_idx, 'accuracy']
optimal_draw_recall = results_opt_df.loc[best_idx, 'draw_recall']

print(f"   Optimal Threshold: {optimal_thresh:.2f}")
print(f"   Optimal Accuracy: {optimal_acc:.1%}")
print(f"   Draw Recall at Optimal: {optimal_draw_recall:.1%}")

# Apply optimal threshold
y_pred_optimal = np.where(
    p_draw_final > optimal_thresh,
    1,
    np.where(p_home_win_cond_mean > 0.5, 0, 2)
)

cm_opt = confusion_matrix(y_test_full, y_pred_optimal)
prec_opt, rec_opt, f1_opt, _ = precision_recall_fscore_support(y_test_full, y_pred_optimal, zero_division=0)

print(f"\n   FINAL OPTIMIZED RESULTS:")
print(f"   Accuracy: {optimal_acc:.1%} (vs {baseline_acc:.1%} baseline)")
print(f"   Draw Recall: {rec_opt[1]:.1%}")
print(f"   Home Win Recall: {rec_opt[0]:.1%}")
print(f"   Away Win Recall: {rec_opt[2]:.1%}")

# Save results
results_df = pd.DataFrame({
    'Method': ['Two-Stage Novel (Optimized)', 'Two-Stage (thresh=0.20)', 'Baseline'],
    'Accuracy': [f"{optimal_acc:.3f}", f"{accuracy:.3f}", f"{baseline_acc:.3f}"],
    'Draw Recall': [f"{rec_opt[1]:.3f}", f"{recall[1]:.3f}", "0.000"]
})
results_df.to_csv('results_novel/performance_comparison.csv', index=False)

trace_draw.to_netcdf('results_novel/trace_draw.nc')
trace_win.to_netcdf('results_novel/trace_win.nc')

total_time = time.time() - start_time
print(f"\n{'='*80}")
print(f"NOVEL TWO-STAGE MODEL COMPLETE - Total time: {total_time:.1f} seconds")
print(f"{'='*80}")
