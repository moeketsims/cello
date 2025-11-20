"""
Bayesian Hierarchical Model for Football Match Prediction - Full Analysis Script
This script runs the complete analysis and generates results for the research paper.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import pymc as pm
import arviz as az
from sklearn.preprocessing import StandardScaler, OneHotEncoder, label_binarize
from sklearn.metrics import log_loss, accuracy_score, confusion_matrix, classification_report
from scipy.special import softmax
import warnings
import os

warnings.filterwarnings('ignore')

# Set style for publication-quality plots
plt.style.use('seaborn-v0_8-paper')
sns.set_palette("husl")
plt.rcParams['figure.dpi'] = 300
plt.rcParams['savefig.dpi'] = 300
plt.rcParams['font.size'] = 10
plt.rcParams['axes.labelsize'] = 11
plt.rcParams['axes.titlesize'] = 12
plt.rcParams['legend.fontsize'] = 9

# Create results directory
os.makedirs('results', exist_ok=True)
os.makedirs('results/figures', exist_ok=True)
os.makedirs('results/tables', exist_ok=True)

print("="*80)
print("BAYESIAN HIERARCHICAL MODEL FOR FOOTBALL MATCH PREDICTION")
print("="*80)

# ============================================================================
# 1. DATA LOADING AND PREPROCESSING
# ============================================================================
print("\n[1/6] Loading and preprocessing data...")

# Load data
df = pd.read_csv('Data/final_dataset.csv')
print(f"Dataset shape: {df.shape}")
print(f"Date range: {df['Date'].min()} to {df['Date'].max()}")

# Convert date and create result labels
df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
df['Result'] = np.where(
    df['FTHG'] > df['FTAG'], 'HW',
    np.where(df['FTHG'] < df['FTAG'], 'AW', 'Draw')
)

# Filter to recent data (2016-08-13 onwards for modeling)
frame = df[df['Date'] >= '2016-08-13'].copy()
print(f"Filtered dataset shape: {frame.shape}")

# Create numeric result codes
frame['Result_code'] = frame['Result'].map({'HW': 0, 'Draw': 1, 'AW': 2})

# Get unique teams
teams = sorted(pd.concat([df['HomeTeam'], df['AwayTeam']]).unique())
n_teams = len(teams)
n_classes = 3
print(f"Number of unique teams: {n_teams}")

# Feature engineering
features = ['HTP', 'DiffPts', 'HTGD', 'ATP', 'ATGD', 'ATGS', 'DiffFormPts', 'ATFormPts']
print(f"Features used: {features}")

# One-hot encode teams
home_teams = pd.get_dummies(frame['HomeTeam'], prefix='home')
away_teams = pd.get_dummies(frame['AwayTeam'], prefix='away')

# Scale continuous features
scaler = StandardScaler()
frame[features] = scaler.fit_transform(frame[features])

# Combine features
X = pd.concat([home_teams, away_teams, frame[features]], axis=1).astype(float)
feature_columns = X.columns.tolist()
X = X.values
y = frame['Result_code'].values

# Create team indices
team_to_idx = {team: idx for idx, team in enumerate(teams)}
home_team_idx = frame['HomeTeam'].map(team_to_idx).values
away_team_idx = frame['AwayTeam'].map(team_to_idx).values

n_features = X.shape[1]
print(f"Total features (including one-hot): {n_features}")
print(f"Training samples: {len(X)}")

# Save data summary
data_summary = {
    'Total Matches': len(frame),
    'Home Wins': int((frame['Result'] == 'HW').sum()),
    'Draws': int((frame['Result'] == 'Draw').sum()),
    'Away Wins': int((frame['Result'] == 'AW').sum()),
    'Number of Teams': n_teams,
    'Features': len(features),
    'Date Range': f"{frame['Date'].min().strftime('%Y-%m-%d')} to {frame['Date'].max().strftime('%Y-%m-%d')}"
}

with open('results/tables/data_summary.txt', 'w') as f:
    f.write("Dataset Summary\n")
    f.write("="*50 + "\n")
    for key, value in data_summary.items():
        f.write(f"{key}: {value}\n")

# Create class distribution table
class_dist = pd.DataFrame({
    'Outcome': ['Home Win', 'Draw', 'Away Win'],
    'Count': [data_summary['Home Wins'], data_summary['Draws'], data_summary['Away Wins']],
    'Percentage': [
        100 * data_summary['Home Wins'] / data_summary['Total Matches'],
        100 * data_summary['Draws'] / data_summary['Total Matches'],
        100 * data_summary['Away Wins'] / data_summary['Total Matches']
    ]
})
class_dist.to_csv('results/tables/class_distribution.csv', index=False)
print("\n✓ Data summary saved")

# ============================================================================
# 2. BUILD BAYESIAN HIERARCHICAL MODEL
# ============================================================================
print("\n[2/6] Building Bayesian hierarchical model...")

with pm.Model() as hierarchical_model:
    # Hyperpriors for team-level effects
    mu_home = pm.Normal('mu_home', mu=0, sigma=1)
    sigma_home = pm.HalfNormal('sigma_home', 0.5)
    
    mu_away = pm.Normal('mu_away', mu=0, sigma=1)
    sigma_away = pm.HalfNormal('sigma_away', 0.5)
    
    mu_ha = pm.Normal('mu_ha', mu=0, sigma=1)
    sigma_ha = pm.HalfNormal('sigma_ha', 0.5)
    
    # Non-centered parameterization for team effects
    a_home_raw = pm.Normal('a_home_raw', mu=0, sigma=1, shape=n_teams)
    a_away_raw = pm.Normal('a_away_raw', mu=0, sigma=1, shape=n_teams)
    home_advantage_raw = pm.Normal('home_advantage_raw', mu=0, sigma=1, shape=n_teams)
    
    a_home = pm.Deterministic('a_home', mu_home + sigma_home * a_home_raw)
    a_away = pm.Deterministic('a_away', mu_away + sigma_away * a_away_raw)
    home_advantage = pm.Deterministic('home_advantage', mu_ha + sigma_ha * home_advantage_raw)
    
    # Fixed effects for features
    beta = pm.Normal('beta', mu=0, sigma=1, shape=(X.shape[1], n_classes))
    intercept = pm.Normal('intercept',
                         mu=[0.61, -0.10, 0.0],
                         sigma=[0.2, 0.2, 0.2],
                         shape=(n_classes,))
    
    # Match-level predictions
    a_home_i = a_home[home_team_idx].reshape((-1, 1))
    a_away_i = a_away[away_team_idx].reshape((-1, 1))
    ha_i = home_advantage[home_team_idx].reshape((-1, 1))
    
    X_beta = pm.math.dot(X, beta)
    team_effects = (a_home_i - a_away_i) + ha_i
    logits = intercept[None, :] + X_beta + team_effects
    
    # Likelihood
    p = pm.math.softmax(logits, axis=1)
    pm.Deterministic("p", p)
    y_obs = pm.Categorical('y_obs', p=p, observed=y)

print("✓ Model built successfully")

# ============================================================================
# 3. SAMPLE FROM POSTERIOR
# ============================================================================
print("\n[3/6] Sampling from posterior (this may take several minutes)...")

with hierarchical_model:
    trace = pm.sample(
        2000, 
        tune=1000, 
        target_accept=0.95, 
        return_inferencedata=True,
        random_seed=42,
        progressbar=True
    )

print("✓ Sampling completed")

# ============================================================================
# 4. MODEL DIAGNOSTICS AND PERFORMANCE EVALUATION
# ============================================================================
print("\n[4/6] Computing model diagnostics and performance metrics...")

# Extract posterior predictions
p_samples = trace.posterior['p'].stack(sample=('chain', 'draw')).values
mean_predictions = np.mean(p_samples, axis=-1)
predicted_classes = np.argmax(mean_predictions, axis=1)

# Compute accuracy metrics
overall_accuracy = accuracy_score(y, predicted_classes)
conf_matrix = confusion_matrix(y, predicted_classes)
class_report = classification_report(y, predicted_classes, 
                                     target_names=['Home Win', 'Draw', 'Away Win'],
                                     output_dict=True)

# Brier score and log loss
y_onehot = label_binarize(y, classes=[0, 1, 2])
brier_score = np.mean(np.sum((mean_predictions - y_onehot)**2, axis=1))
logloss = log_loss(y, mean_predictions)

# Uncertainty quantification
epistemic_uncertainty = np.mean(np.var(p_samples, axis=-1))
entropy = -np.sum(mean_predictions * np.log(mean_predictions + 1e-10), axis=1)
aleatoric_uncertainty = np.mean(entropy)
total_uncertainty = epistemic_uncertainty + aleatoric_uncertainty

# MCMC diagnostics
rhat_beta = az.rhat(trace, var_names=['beta']).to_array().values.flatten()
rhat_intercept = az.rhat(trace, var_names=['intercept']).to_array().values.flatten()
ess_bulk_beta = az.ess(trace, var_names=['beta'], method='bulk').to_array().values.flatten()
ess_tail_beta = az.ess(trace, var_names=['beta'], method='tail').to_array().values.flatten()

# Save performance metrics
performance_metrics = {
    'Overall Accuracy': f"{overall_accuracy:.4f}",
    'Home Win Accuracy': f"{class_report['Home Win']['recall']:.4f}",
    'Draw Accuracy': f"{class_report['Draw']['recall']:.4f}",
    'Away Win Accuracy': f"{class_report['Away Win']['recall']:.4f}",
    'Brier Score': f"{brier_score:.4f}",
    'Log Loss': f"{logloss:.4f}",
    'Epistemic Uncertainty': f"{epistemic_uncertainty:.4f}",
    'Aleatoric Uncertainty': f"{aleatoric_uncertainty:.4f}",
    'Total Uncertainty': f"{total_uncertainty:.4f}",
    'Mean R-hat (beta)': f"{np.mean(rhat_beta):.4f}",
    'Min ESS bulk (beta)': f"{np.min(ess_bulk_beta):.0f}",
    'Min ESS tail (beta)': f"{np.min(ess_tail_beta):.0f}"
}

with open('results/tables/performance_metrics.txt', 'w') as f:
    f.write("Model Performance Metrics\n")
    f.write("="*50 + "\n")
    for key, value in performance_metrics.items():
        f.write(f"{key}: {value}\n")

# Save confusion matrix
conf_df = pd.DataFrame(conf_matrix, 
                       index=['True HW', 'True D', 'True AW'],
                       columns=['Pred HW', 'Pred D', 'Pred AW'])
conf_df.to_csv('results/tables/confusion_matrix.csv')

# Save detailed classification report
class_report_df = pd.DataFrame(class_report).T
class_report_df.to_csv('results/tables/classification_report.csv')

print("✓ Performance metrics computed")

# ============================================================================
# 5. GENERATE PUBLICATION-QUALITY FIGURES
# ============================================================================
print("\n[5/6] Generating publication-quality figures...")

# Figure 1: Class distribution
fig, ax = plt.subplots(figsize=(8, 5))
colors = ['#2E86AB', '#A23B72', '#F18F01']
class_dist.plot(x='Outcome', y='Count', kind='bar', ax=ax, color=colors, legend=False)
ax.set_xlabel('Match Outcome', fontweight='bold')
ax.set_ylabel('Number of Matches', fontweight='bold')
ax.set_title('Distribution of Match Outcomes (2016-2020)', fontweight='bold')
ax.set_xticklabels(class_dist['Outcome'], rotation=0)
for i, (count, pct) in enumerate(zip(class_dist['Count'], class_dist['Percentage'])):
    ax.text(i, count + 10, f'{count}\n({pct:.1f}%)', ha='center', fontweight='bold')
plt.tight_layout()
plt.savefig('results/figures/fig1_class_distribution.png', dpi=300, bbox_inches='tight')
plt.close()

# Figure 2: Confusion matrix heatmap
fig, ax = plt.subplots(figsize=(8, 6))
sns.heatmap(conf_matrix, annot=True, fmt='d', cmap='Blues', 
            xticklabels=['Home Win', 'Draw', 'Away Win'],
            yticklabels=['Home Win', 'Draw', 'Away Win'],
            cbar_kws={'label': 'Count'}, ax=ax)
ax.set_xlabel('Predicted Outcome', fontweight='bold')
ax.set_ylabel('True Outcome', fontweight='bold')
ax.set_title('Confusion Matrix', fontweight='bold')
plt.tight_layout()
plt.savefig('results/figures/fig2_confusion_matrix.png', dpi=300, bbox_inches='tight')
plt.close()

# Figure 3: Feature importance
beta_samples = trace.posterior['beta'].stack(sample=('chain', 'draw')).values
beta_samples = beta_samples.transpose(2, 0, 1)
mean_abs_beta = np.mean(np.abs(beta_samples), axis=(0, 2))

importance_df = pd.DataFrame({
    'Feature': feature_columns,
    'Importance': mean_abs_beta
})
importance_df = importance_df[~importance_df['Feature'].str.startswith('home_')]
importance_df = importance_df[~importance_df['Feature'].str.startswith('away_')]
importance_df = importance_df.sort_values('Importance', ascending=True).tail(8)

fig, ax = plt.subplots(figsize=(8, 5))
colors_grad = plt.cm.viridis(np.linspace(0.3, 0.9, len(importance_df)))
ax.barh(importance_df['Feature'], importance_df['Importance'], color=colors_grad)
ax.set_xlabel('Mean Absolute Coefficient', fontweight='bold')
ax.set_ylabel('Feature', fontweight='bold')
ax.set_title('Feature Importance for Match Outcome Prediction', fontweight='bold')
ax.grid(axis='x', alpha=0.3)
plt.tight_layout()
plt.savefig('results/figures/fig3_feature_importance.png', dpi=300, bbox_inches='tight')
plt.close()

# Figure 4: Posterior distributions of key parameters
fig, axes = plt.subplots(2, 2, figsize=(12, 10))

# Intercepts
intercept_samples = trace.posterior['intercept'].stack(sample=('chain', 'draw')).values
for i, (ax, label) in enumerate(zip(axes[0, :], ['Home Win', 'Draw'])):
    az.plot_posterior(trace, var_names=['intercept'], coords={'intercept_dim_0': i}, ax=ax)
    ax.set_title(f'Intercept: {label}', fontweight='bold')

# Hyperparameters
az.plot_posterior(trace, var_names=['mu_home'], ax=axes[1, 0])
axes[1, 0].set_title('Home Team Effect (μ_home)', fontweight='bold')

az.plot_posterior(trace, var_names=['mu_ha'], ax=axes[1, 1])
axes[1, 1].set_title('Home Advantage (μ_ha)', fontweight='bold')

plt.tight_layout()
plt.savefig('results/figures/fig4_posterior_parameters.png', dpi=300, bbox_inches='tight')
plt.close()

# Figure 5: Calibration curves
from sklearn.calibration import calibration_curve

fig, axes = plt.subplots(1, 3, figsize=(15, 4))
outcome_names = ['Home Win', 'Draw', 'Away Win']
colors = ['#2E86AB', '#A23B72', '#F18F01']

for i, (ax, name, color) in enumerate(zip(axes, outcome_names, colors)):
    prob_k = mean_predictions[:, i]
    true_k = y_onehot[:, i]
    prob_true, prob_pred = calibration_curve(true_k, prob_k, n_bins=10, strategy='uniform')
    
    ax.plot(prob_pred, prob_true, marker='o', linewidth=2, color=color, label=name)
    ax.plot([0, 1], [0, 1], linestyle='--', color='gray', label='Perfect calibration')
    ax.set_xlabel('Mean Predicted Probability', fontweight='bold')
    ax.set_ylabel('Fraction of Positives', fontweight='bold')
    ax.set_title(f'{name}', fontweight='bold')
    ax.legend()
    ax.grid(alpha=0.3)
    ax.set_xlim([0, 1])
    ax.set_ylim([0, 1])

plt.tight_layout()
plt.savefig('results/figures/fig5_calibration_curves.png', dpi=300, bbox_inches='tight')
plt.close()

# Figure 6: Trace plots (selected parameters)
axes = az.plot_trace(trace, var_names=['intercept', 'mu_home', 'mu_away', 'mu_ha'], 
                     figsize=(12, 10), compact=True)
plt.tight_layout()
plt.savefig('results/figures/fig6_trace_plots.png', dpi=300, bbox_inches='tight')
plt.close()

# Figure 7: R-hat diagnostic
fig, ax = plt.subplots(figsize=(8, 5))
ax.hist(rhat_beta, bins=30, edgecolor='black', alpha=0.7, color='#2E86AB')
ax.axvline(x=1.01, color='red', linestyle='--', linewidth=2, label='R-hat = 1.01 threshold')
ax.set_xlabel('R-hat Value', fontweight='bold')
ax.set_ylabel('Frequency', fontweight='bold')
ax.set_title('Distribution of R-hat Values (β coefficients)', fontweight='bold')
ax.legend()
ax.grid(alpha=0.3)
plt.tight_layout()
plt.savefig('results/figures/fig7_rhat_diagnostic.png', dpi=300, bbox_inches='tight')
plt.close()

# Figure 8: Uncertainty quantification by outcome
uncertainty_by_outcome = []
for i in range(3):
    mask = (y == i)
    unc = np.var(p_samples[mask, i, :], axis=-1)
    uncertainty_by_outcome.append(unc.mean())

fig, ax = plt.subplots(figsize=(8, 5))
x_pos = np.arange(3)
ax.bar(x_pos, uncertainty_by_outcome, color=['#2E86AB', '#A23B72', '#F18F01'])
ax.set_xticks(x_pos)
ax.set_xticklabels(['Home Win', 'Draw', 'Away Win'])
ax.set_ylabel('Mean Epistemic Uncertainty', fontweight='bold')
ax.set_xlabel('True Outcome', fontweight='bold')
ax.set_title('Epistemic Uncertainty by Match Outcome', fontweight='bold')
ax.grid(axis='y', alpha=0.3)
plt.tight_layout()
plt.savefig('results/figures/fig8_uncertainty_by_outcome.png', dpi=300, bbox_inches='tight')
plt.close()

print("✓ All figures generated")

# ============================================================================
# 6. SAVE FEATURE IMPORTANCE TABLE
# ============================================================================
print("\n[6/6] Saving additional tables...")

# Feature importance by outcome class
mean_beta = np.mean(beta_samples, axis=0)
feature_importance_by_class = pd.DataFrame(
    mean_beta[-8:, :],  # Last 8 features (continuous variables)
    index=features,
    columns=['Home Win', 'Draw', 'Away Win']
)
feature_importance_by_class.to_csv('results/tables/feature_importance_by_class.csv')

# Team strength estimates
team_strength = pd.DataFrame({
    'Team': teams,
    'Home_Ability': trace.posterior['a_home'].mean(dim=['chain', 'draw']).values,
    'Away_Ability': trace.posterior['a_away'].mean(dim=['chain', 'draw']).values,
    'Home_Advantage': trace.posterior['home_advantage'].mean(dim=['chain', 'draw']).values
})
team_strength = team_strength.sort_values('Home_Ability', ascending=False)
team_strength.to_csv('results/tables/team_strength_estimates.csv', index=False)

print("✓ Additional tables saved")

print("\n" + "="*80)
print("ANALYSIS COMPLETE!")
print("="*80)
print(f"\nResults saved in: results/")
print(f"  - Figures: results/figures/ (8 figures)")
print(f"  - Tables: results/tables/ (6 tables)")
print(f"\nKey findings:")
print(f"  - Overall Accuracy: {overall_accuracy:.2%}")
print(f"  - Brier Score: {brier_score:.4f}")
print(f"  - Log Loss: {logloss:.4f}")
print(f"  - Epistemic Uncertainty: {epistemic_uncertainty:.4f}")
print(f"  - Mean R-hat: {np.mean(rhat_beta):.4f}")
print("="*80)


