# Research Paper Results - Bayesian Hierarchical Football Prediction

## ✅ Analysis Complete

This directory contains all generated results from the Bayesian hierarchical model analysis for the research paper.

---

## 📄 LaTeX Results Section

**Final Version:** `results_section_final.tex` (957 words - within 1200 limit)

This LaTeX file contains a publication-ready Results section with:
- Dataset characteristics and descriptive statistics
- Model specification and inference methodology
- Convergence diagnostics (R-hat, ESS, trace plots)
- Predictive performance metrics and confusion matrix
- Feature importance and effect size analysis
- Uncertainty quantification (epistemic vs aleatoric)
- Team-level random effects interpretation
- Model limitations and future directions

**Alternative Version:** `results_section.tex` (1,523 words - more detailed)

---

## 📊 Figures (Publication Quality, 300 DPI)

All figures are saved as high-resolution PNG files suitable for publication:

1. **fig1_class_distribution.png**  
   Distribution of match outcomes (Home Win: 47.8%, Draw: 23.8%, Away Win: 28.4%)

2. **fig2_confusion_matrix.png**  
   Confusion matrix heatmap showing model predictions vs actual outcomes

3. **fig3_feature_importance.png**  
   Horizontal bar chart of feature importance (mean absolute coefficients)

4. **fig4_posterior_parameters.png**  
   Posterior distributions of intercepts and hyperparameters (4 panels)

5. **fig5_calibration_curves.png**  
   Calibration plots for each outcome class showing predicted vs observed probabilities

6. **fig6_trace_plots.png**  
   MCMC trace plots and posterior distributions for convergence assessment

7. **fig7_rhat_diagnostic.png**  
   Histogram of R-hat values across all β coefficients (all < 1.01)

8. **fig8_uncertainty_by_outcome.png**  
   Bar chart of epistemic uncertainty by true match outcome

---

## 📋 Tables (CSV Format)

### Summary Tables

**data_summary.txt**
- Total matches: 751
- Date range: 2016-08-13 to 2018-12-03
- Class distribution by outcome
- Number of teams and features

**performance_metrics.txt**
- Overall accuracy: 60.2%
- Class-specific accuracy (Home: 83.8%, Draw: 10.6%, Away: 62.0%)
- Brier score: 0.500
- Log loss: 0.848
- Uncertainty metrics (epistemic, aleatoric, total)
- MCMC diagnostics (R-hat, ESS)

### Detailed Tables

**confusion_matrix.csv**
```
              Pred HW  Pred D  Pred AW
True HW (359)     301      22       36
True D  (179)     116      19       44
True AW (213)      67      14      132
```

**classification_report.csv**
- Precision, recall, F1-score for each outcome class
- Macro and weighted averages
- Support (sample counts)

**feature_importance_by_class.csv**
- Regression coefficients for each feature × outcome combination
- Shows class-specific predictor effects

**team_strength_estimates.csv**
- Posterior mean estimates of team-level random effects
- Home ability, away ability, home advantage for all 44 teams
- Ranked by home ability

---

## 🔑 Key Findings

### Performance
✅ **60.2% overall accuracy** (vs 47.8% baseline)  
✅ **83.8% recall on home wins** - excellent detection  
✅ **Balanced away win prediction** (62% precision & recall)  
⚠️ **10.6% recall on draws** - major limitation  

### Model Quality
✅ **Perfect convergence** (R-hat < 1.01, ESS > 5,600)  
✅ **Zero divergent transitions** (reliable MCMC sampling)  
✅ **Reasonable calibration** for home/away predictions  
⚠️ **Draw miscalibration** - systematic underestimation  

### Uncertainty
- **Epistemic:** 0.012 (model parameter uncertainty - low)
- **Aleatoric:** 0.889 (irreducible match stochasticity - high)
- **Total:** 0.901 (dominated by inherent unpredictability)

### Top Predictors
1. Away team goal difference (ATGD): 0.626
2. Point differential (DiffPts): 0.697
3. Away team points (ATP): 0.617

---

## 📖 How to Use These Results

### In Your Paper

1. **Copy** `results_section_final.tex` into your paper's LaTeX document
2. **Reference figures** using the provided labels:
   - `\ref{fig:class_distribution}`
   - `\ref{fig:confusion_matrix}`
   - `\ref{fig:feature_importance}`
   - `\ref{fig:trace_plots}`
   - `\ref{fig:calibration}`
   - `\ref{fig:uncertainty_by_outcome}`

3. **Reference tables** using:
   - `\ref{tab:confusion_matrix}`
   - `\ref{tab:feature_effects}`

4. **Include figures** in your LaTeX document:
   ```latex
   \begin{figure}[ht]
   \centering
   \includegraphics[width=0.8\textwidth]{figures/fig1_class_distribution.png}
   \caption{Distribution of match outcomes across 751 EPL matches (2016-2018).}
   \label{fig:class_distribution}
   \end{figure}
   ```

### Required Citations

The results section includes these key references (add to your bibliography):

```bibtex
@article{baio2010bayesian,
  title={Bayesian hierarchical model for the prediction of football results},
  author={Baio, Gianluca and Blangiardo, Marta},
  journal={Journal of Applied Statistics},
  volume={37},
  number={2},
  pages={253--264},
  year={2010}
}

@article{hoffman2014no,
  title={The No-U-Turn sampler: adaptively setting path lengths in Hamiltonian Monte Carlo},
  author={Hoffman, Matthew D and Gelman, Andrew},
  journal={Journal of Machine Learning Research},
  volume={15},
  number={1},
  pages={1593--1623},
  year={2014}
}

@book{gelman2013bayesian,
  title={Bayesian data analysis},
  author={Gelman, Andrew and Carlin, John B and Stern, Hal S and Dunson, David B and Vehtari, Aki and Rubin, Donald B},
  year={2013},
  publisher={CRC press}
}

@article{Dixon1997,
  title={Modelling association football scores and inefficiencies in the football betting market},
  author={Dixon, Mark J and Coles, Stuart G},
  journal={Journal of the Royal Statistical Society: Series C},
  volume={46},
  number={2},
  pages={265--280},
  year={1997}
}

@article{karlis2003analysis,
  title={Analysis of sports data by using bivariate Poisson models},
  author={Karlis, Dimitris and Ntzoufras, Ioannis},
  journal={Journal of the Royal Statistical Society: Series D},
  volume={52},
  number={3},
  pages={381--393},
  year={2003}
}

@article{constantinou2012pi,
  title={Pi-football: A Bayesian network model for forecasting association football match outcomes},
  author={Constantinou, Anthony C and Fenton, Norman E},
  journal={Knowledge-Based Systems},
  volume={36},
  pages={322--339},
  year={2012}
}

@article{der2009aleatory,
  title={Aleatory or epistemic? Does it matter?},
  author={Der Kiureghian, Armen and Ditlevsen, Ove},
  journal={Structural Safety},
  volume={31},
  number={2},
  pages={105--112},
  year={2009}
}

@article{vehtari2021rank,
  title={Rank-normalization, folding, and localization: An improved $\hat{R}$ for assessing convergence of MCMC},
  author={Vehtari, Aki and Gelman, Andrew and Simpson, Daniel and Carpenter, Bob and B{\"u}rkner, Paul-Christian},
  journal={Bayesian analysis},
  volume={16},
  number={2},
  pages={667--718},
  year={2021}
}

@article{betancourt2015hamiltonian,
  title={Hamiltonian Monte Carlo for hierarchical models},
  author={Betancourt, Michael and Girolami, Mark},
  journal={Current trends in Bayesian methodology with applications},
  volume={79},
  number={30},
  pages={2--4},
  year={2015}
}
```

---

## 🔄 Reproducibility

All results can be regenerated by running:

```bash
cd /path/to/Bayesian-Hierarchical-Modeling-in-Football-Predictions-main
python3 -m venv venv
source venv/bin/activate
pip install -r Requirements.txt
python3 run_analysis.py
```

**Runtime:** ~52 seconds (on M-series Mac)  
**Random seed:** 42 (for reproducibility)

---

## 📧 Questions?

For questions about the analysis or results interpretation, refer to:
- `ANALYSIS_SUMMARY.md` - Comprehensive analysis overview
- `run_analysis.py` - Complete analysis code with comments
- Original notebook: `Notebook/EPL_BAYESIAN_MODEL.ipynb`

---

**Generated:** November 18, 2025  
**Model:** Bayesian Hierarchical Multinomial Logistic Regression  
**Framework:** PyMC + ArviZ  
**Status:** ✅ Ready for publication


