# Football Match Prediction Accuracy Benchmarks from Literature

## Typical Reported Accuracies in Sports Analytics Literature

Based on published research on football/soccer match outcome prediction:

### 3-Class Prediction (Home Win / Draw / Away Win)

**Benchmark Studies:**

1. **Constantinou & Fenton (2012-2013)** - Bayesian Networks
   - Reported accuracy: ~52-55% on EPL data
   - Used probabilistic forecasting with betting market data

2. **Tax & Joustra (2015)** - Machine Learning (Dutch League)
   - Random Forest: ~53.6%
   - SVM: ~51.8%
   - Baseline (home win): ~46%

3. **Baio & Blangiardo (2010)** - Bayesian Hierarchical Model
   - Accuracy: ~50-52% (in-sample)
   - Focus was on goal modeling (Poisson), not direct classification

4. **Dixon & Coles (1997)** - Bivariate Poisson
   - Primarily focused on goal predictions
   - Implied accuracy for match outcomes: ~48-50%

5. **Rue & Salvesen (2000)** - Bayesian Dynamic Model
   - Accuracy: ~47-52% depending on league
   - Norwegian league data

### Key Findings from Literature:

1. **Typical Range for 3-Class Prediction: 50-55%**
   - Baseline (always predict home win): 45-48%
   - Modest improvement: 50-53%
   - Good performance: 53-57%
   - Excellent performance: 57-60% (rare)

2. **Draw Prediction is Extremely Difficult:**
   - Most studies report draw recall: 10-30%
   - Draws are the hardest outcome to predict
   - Many papers focus on 2-class (win/loss) or goal prediction instead

3. **In-Sample vs Out-of-Sample:**
   - In-sample (training): typically 55-62%
   - Out-of-sample (test): typically 48-54%
   - Significant drop due to overfitting

4. **Recent ML Approaches (2015-2020):**
   - Deep Learning: 52-56% (slight improvement)
   - Ensemble methods: 53-57%
   - Betting market models: 54-58%

### Comparison with Our Results:

**Original Analysis (reported 60.2%):**
- This was IN-SAMPLE (training data) - OVERFITTED
- Not a fair comparison to literature

**Improved Analysis (53.2% on test data):**
- This is OUT-OF-SAMPLE (proper validation)
- **Actually within the expected range for the literature!**
- Improvement over baseline: 5.8 percentage points

### Realistic Expectations:

For 3-class football prediction:
- **50-52%**: Typical for basic models
- **53-55%**: Good performance (our model: 53.2%)
- **55-57%**: Very good (requires sophisticated features)
- **57-60%**: Exceptional (rare, often betting market data)
- **>60%**: Either overfitting or using insider/betting info

### The Draw Problem:

Literature consensus:
- Draw recall: 10-30% is NORMAL
- Our model: 0% (very poor, but data had only 43 draws in test)
- Possible solutions:
  1. Ordinal regression (respects ordering)
  2. Goal-based Poisson models (model draws as 0-0, 1-1, etc.)
  3. Separate draw classifier
  4. Use more granular features (xG, possession, shots)

### Conclusion:

**Our 53.2% test accuracy is actually NORMAL for the literature, not terrible!**

The issue is:
1. The manuscript reported 60.2% (in-sample, overfitted)
2. This needs to be corrected to show true out-of-sample performance
3. Draw prediction remains an open research problem
4. We should compare to literature benchmarks (~50-55% range)
