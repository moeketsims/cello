"""
Optimize decision threshold for two-stage model
"""
import numpy as np
from sklearn.metrics import accuracy_score, precision_recall_fscore_support

# Load the predictions (assuming we saved them)
# For now, let's simulate with the structure

# We'll modify run_novel_model.py to save predictions and then optimize
print("This script requires predictions to be saved from run_novel_model.py")
print("Add the following to run_novel_model.py before evaluation:")
print("""
# Save predictions for threshold optimization
np.savez('results_novel/predictions.npz',
         p_draw=p_draw_final,
         p_home_win_cond=p_home_win_cond_mean,
         y_true=y_test_full)
""")
print("\nThen run this script to find optimal threshold")
