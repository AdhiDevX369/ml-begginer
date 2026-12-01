"""
Week 04 Lab: Data Preprocessing & Exploratory Data Analysis (EDA)
3-Month AI & ML Engineering Bootcamp • Adithya Bandara

Topics Covered:
1. Exploratory Data Analysis (EDA): Shape, missing values, summary stats, skewness & correlations
2. Outlier Detection: Tukey's 1.5 x IQR rule + domain filtering
3. Leak-Free 80/20 Train/Test Split (Split FIRST before computing any statistics!)
4. Missing Value Imputation: Train Median for skewed numeric (sqft = 3,500) & Train Mode for categories ('Brand New')
5. Feature Scaling: Standardization (z-score: mean 0, std 1) vs Min-Max Normalization [0, 1]
6. Categorical Encoding: Ordinal Encoding (Condition 0..3) & One-Hot Encoding (Prime Colombo 7 indicator)
7. Model Comparison: Watch Test R² climb from 0.559 -> 0.761 -> 0.857 and Test RMSE drop from Rs 137.9M -> Rs 78.7M!
"""

import numpy as np
import pandas as pd

# 1. Load the 41-listing Week 04 Sri Lankan Real Estate Dataset
df_raw = pd.read_csv("sl_real_estate_week04_dataset.csv")
print("Raw scraped shape:", df_raw.shape)

# 2. Parse numeric values from raw text strings & filter contractor build-cost ads
df = df_raw[~df_raw["raw_price"].str.contains("Build Cost Only", na=False)].copy()
for col, raw in [
    ("bedrooms", "raw_beds"),
    ("sqft", "raw_sqft"),
    ("perches", "raw_perches"),
    ("price_m_lkr", "raw_price"),
]:
    df[col] = (
        df[raw]
        .astype(str)
        .str.replace(",", "", regex=False)
        .str.extract(r"(\d+\.?\d*)")[0]
        .astype(float)
    )

print("\nMissing values per column before imputation:")
print(df[["city", "condition", "sqft", "perches", "bedrooms", "price_m_lkr"]].isna().sum())

# 3. Tukey's 1.5 * IQR Outlier Fence on Price
q1 = df["price_m_lkr"].quantile(0.25)
q3 = df["price_m_lkr"].quantile(0.75)
iqr = q3 - q1
upper_fence = q3 + 1.5 * iqr
print(f"\nIQR Check -> Q1: Rs {q1:.2f}M | Q3: Rs {q3:.2f}M | IQR: Rs {iqr:.2f}M | Upper Fence: Rs {upper_fence:.2f}M")

# Filter out the extreme Rs 2,000M (69-perch) diplomatic estate outlier
df_clean = df[df["price_m_lkr"] <= 750].copy().reset_index(drop=True)
print(f"Cleaned dataset: {len(df_clean)} Colombo & suburban houses.")

# 4. Leak-Free 80/20 Train/Test Split (Split FIRST!)
rng = np.random.default_rng(31)
indices = rng.permutation(len(df_clean))
test_idx, train_idx = indices[:8], indices[8:]

train_df = df_clean.loc[train_idx].copy().reset_index(drop=True)
test_df = df_clean.loc[test_idx].copy().reset_index(drop=True)

# 5. Impute Missing Values Using TRAIN Statistics ONLY
train_sqft_median = train_df["sqft"].median()
train_cond_mode = train_df["condition"].mode()[0]

for part in (train_df, test_df):
    part["sqft"] = part["sqft"].fillna(train_sqft_median)
    part["condition"] = part["condition"].fillna(train_cond_mode)

print(f"\nImputed missing sqft with Train Median ({train_sqft_median:.0f} sqft) and condition with Train Mode ('{train_cond_mode}').")

# 6. Encode Categorical Features (Ordinal Condition + One-Hot Prime Zone)
cond_map = {"Needs Work": 0.0, "Good": 1.0, "Renovated": 2.0, "Brand New": 3.0}
for part in (train_df, test_df):
    part["cond_ord"] = part["condition"].map(cond_map)
    part["zone_col7"] = (part["city"] == "Colombo 7").astype(float)

# 7. Standardize Numeric Features (z = (x - train_mean) / train_std)
num_cols = ["sqft", "perches", "bedrooms", "dist_fort_km"]
train_means = train_df[num_cols].mean()
train_stds = train_df[num_cols].std(ddof=0)

X_tr_scaled = (train_df[num_cols] - train_means) / train_stds
X_te_scaled = (test_df[num_cols] - train_means) / train_stds

X_train_full = pd.concat([X_tr_scaled, train_df[["cond_ord", "zone_col7"]]], axis=1)
X_test_full = pd.concat([X_te_scaled, test_df[["cond_ord", "zone_col7"]]], axis=1)


# 8. Fit & Compare Models Across Preprocessing Stages
def fit_and_eval(X_tr, y_tr, X_te, y_te, label):
    X_b_tr = np.column_stack([np.ones(len(X_tr)), X_tr])
    X_b_te = np.column_stack([np.ones(len(X_te)), X_te])
    theta, _, _, _ = np.linalg.lstsq(X_b_tr, y_tr, rcond=None)
    preds = X_b_te @ theta
    mae = np.mean(np.abs(y_te - preds))
    rmse = np.sqrt(np.mean((y_te - preds) ** 2))
    r2 = 1.0 - np.sum((y_te - preds) ** 2) / np.sum((y_te - np.mean(y_te)) ** 2)
    print(f"{label:38s} -> Test MAE: Rs {mae:6.2f}M | Test RMSE: Rs {rmse:6.2f}M | Test R2: {r2:.3f}")


print("\n=== Model Progression on Unseen Test Houses ===")
y_tr = train_df["price_m_lkr"].values
y_te = test_df["price_m_lkr"].values

fit_and_eval(train_df[["sqft"]].values, y_tr, test_df[["sqft"]].values, y_te, "1. Size Only (1 Raw Feature)")
fit_and_eval(train_df[num_cols].values, y_tr, test_df[num_cols].values, y_te, "2. 4 Numeric Features (Cleaned)")
fit_and_eval(X_train_full.values, y_tr, X_test_full.values, y_te, "3. Full Pipeline (Scaled + Encoded)")