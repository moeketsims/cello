# Bayesian Hierarchical Model for Football Predictions - Analysis Summary

## Analysis Completed Successfully ✓

**Date:** November 18, 2025  
**Analysis Duration:** ~52 seconds (MCMC sampling)  
**Environment:** Python 3.13.3 with PyMC/ArviZ

---

## Key Results

### Model Performance
- **Overall Accuracy:** 60.2%
- **Brier Score:** 0.500
- **Log Loss:** 0.848

### Performance by Outcome Class
| Outcome   | Precision | Recall | F1-Score | Support |
|-----------|-----------|--------|----------|---------|
| Home Win  | 62.2%     | 83.8%  | 71.4%    | 359     |
| Draw      | 34.5%     | 10.6%  | 16.2%    | 179     |
| Away Win  | 62.3%     | 62.0%  | 62.1%    | 213     |

### Uncertainty Quantification
- **Epistemic Uncertainty:** 0.012 (low - model parameters well-constrained)
- **Aleatoric Uncertainty:** 0.889 (high - irreducible match stochasticity)
- **Total Uncertainty:** 0.901

### MCMC Diagnostics
- **Mean R-hat:** 1.0003 (excellent convergence, all < 1.01)
- **Min ESS Bulk:** 5,621 (well above 400 threshold)
- **Min ESS Tail:** 4,534 (adequate tail behavior)
- **Sampling Time:** 52 seconds
- **Divergent Transitions:** 0 (perfect sampling)

---

## Dataset Characteristics

- **Total Matches:** 751
- **Date Range:** August 13, 2016 - December 3, 2018
- **Teams:** 44 unique EPL teams
- **Features:** 8 continuous predictors + team-specific random effects

### Class Distribution
- Home Wins: 359 (47.8%)
- Draws: 179 (23.8%)
- Away Wins: 213 (28.4%)

---

## Top Feature Importance (Mean Absolute Coefficient)

1. **DiffPts** (Point Differential): 0.697
2. **ATGD** (Away Team Goal Difference): 0.626
3. **ATP** (Away Team Points): 0.617
4. **HTP** (Home Team Points): 0.604
5. **HTGD** (Home Team Goal Difference): 0.554

---

## Feature Effects by Outcome

### Home Win Predictors
- **HTGD** (+0.447): Strong positive effect
- **ATP** (+0.314): Surprisingly positive
- **ATGD** (-0.623): Strong negative effect

### Draw Predictors
- **HTP** (+0.204): Moderate positive
- **HTGD** (-0.368): Strong negative effect
- **ATGS** (-0.121): Weak negative

### Away Win Predictors
- **ATGD** (+0.539): Strongest predictor
- **DiffPts** (+0.256): Positive differential favors away wins
- **ATP** (-0.377): Complex interaction effect

---

## Generated Outputs

### Figures (8 total)
1. `fig1_class_distribution.png` - Match outcome distribution
2. `fig2_confusion_matrix.png` - Prediction confusion matrix
3. `fig3_feature_importance.png` - Feature importance rankings
4. `fig4_posterior_parameters.png` - Key parameter posteriors
5. `fig5_calibration_curves.png` - Probability calibration by class
6. `fig6_trace_plots.png` - MCMC convergence diagnostics
7. `fig7_rhat_diagnostic.png` - R-hat distribution
8. `fig8_uncertainty_by_outcome.png` - Uncertainty decomposition

### Tables (6 total)
1. `data_summary.txt` - Dataset overview
2. `performance_metrics.txt` - Model evaluation metrics
3. `confusion_matrix.csv` - Detailed confusion matrix
4. `classification_report.csv` - Precision/recall/F1 by class
5. `feature_importance_by_class.csv` - Class-specific coefficients
6. `team_strength_estimates.csv` - Team random effects

### Research Paper
- `results_section.tex` - Complete LaTeX results section (~1,185 words)

---

## Key Findings

### Strengths
✅ **Excellent Convergence:** All MCMC diagnostics indicate reliable inference  
✅ **Strong Home Win Prediction:** 83.8% recall captures most home victories  
✅ **Balanced Away Win Performance:** 62% precision and recall  
✅ **Principled Uncertainty:** Bayesian framework quantifies prediction confidence  
✅ **Interpretable Effects:** Feature coefficients have clear substantive meaning

### Limitations
⚠️ **Poor Draw Prediction:** Only 10.6% recall - major weakness  
⚠️ **Calibration Issues:** Draws systematically under-predicted  
⚠️ **Temporal Limitations:** Cumulative stats don't capture recent momentum  
⚠️ **Feature Engineering:** Limited to aggregate statistics

---

## Model Specification Summary

**Likelihood:** Categorical (Multinomial Logistic Regression)

**Hierarchy:**
1. **Population-level:** μ_home, μ_away, μ_ha (+ scale parameters)
2. **Team-level:** a_home[j], a_away[j], home_advantage[j] for 44 teams
3. **Match-level:** softmax(intercept + X·β + team_effects)

**Priors:**
- Hyperpriors: Normal(0, 1) for population means, HalfNormal(0.5) for scales
- Team effects: Non-centered parameterization for efficiency
- Feature effects (β): Normal(0, 1)
- Intercepts: Informative priors based on empirical class frequencies

**Inference:**
- Algorithm: NUTS (No-U-Turn Sampler)
- Chains: 4 parallel chains
- Samples: 2,000 per chain (+ 1,000 tuning)
- Total posterior draws: 8,000
- Target acceptance: 0.95

---

## Recommended Next Steps

1. **Improve Draw Prediction:**
   - Explore ordered logistic regression
   - Test alternative likelihood specifications
   - Engineer draw-specific features (e.g., "evenness" metrics)

2. **Temporal Modeling:**
   - Add time-varying coefficients
   - Incorporate recent form (last 5 matches)
   - Model momentum effects

3. **Feature Enhancement:**
   - Player-level statistics
   - Head-to-head records
   - Rest days and fixture congestion
   - Tactical formation data

4. **Validation:**
   - Out-of-sample testing on 2019-20 season
   - Cross-validation within training period
   - Compare to betting market odds

5. **Model Extensions:**
   - Bayesian model averaging across specifications
   - Ensemble with machine learning models
   - Temporal dependence (autoregressive effects)

---

## Citation Information

**Model Reference:**
```latex
@article{baio2010bayesian,
  title={Bayesian hierarchical model for the prediction of football results},
  author={Baio, Gianluca and Blangiardo, Marta},
  journal={Journal of Applied Statistics},
  volume={37},
  number={2},
  pages={253--264},
  year={2010}
}
```

**NUTS Sampler:**
```latex
@article{hoffman2014no,
  title={The No-U-Turn sampler: adaptively setting path lengths in Hamiltonian Monte Carlo},
  author={Hoffman, Matthew D and Gelman, Andrew},
  journal={Journal of Machine Learning Research},
  volume={15},
  number={1},
  pages={1593--1623},
  year={2014}
}
```

---

## Reproducibility

All analysis code is available in:
- `run_analysis.py` - Complete analysis pipeline
- `Notebook/EPL_BAYESIAN_MODEL.ipynb` - Interactive exploration

**Dependencies:** See `Requirements.txt`
- pymc >= 5.0
- arviz >= 0.15
- pandas, numpy, scikit-learn
- matplotlib, seaborn

**Computational Resources:**
- Runtime: ~1 minute on modern laptop (M-series Mac)
- Memory: ~2GB peak
- Parallelization: 4 MCMC chains

**Random Seed:** 42 (for reproducibility)

---

**Analysis completed:** ✅  
**LaTeX results section:** ✅ (1,185 words)  
**All figures generated:** ✅ (8/8)  
**All tables generated:** ✅ (6/6)


