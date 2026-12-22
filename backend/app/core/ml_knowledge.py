"""
ml_knowledge.py — Built-in notes on ML and statistics concepts for beginners.

Questions like "what is the median?", "StandardScaler vs MinMaxScaler" or
"what is overfitting?" are answered from these notes: instant, no LLM,
and always correct. Some notes add a line computed on the user's own
data ("In your data: the median of Insulin is 125, the mean is 155"), so
the concept is shown on numbers the user recognises.

Matching is by aliases on word boundaries, longest first, so "mean
squared error" is not read as "mean". Up to MAX_TOPICS notes are
returned for comparison questions ("label vs one-hot encoding").
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd

MAX_TOPICS = 3


@dataclass
class Topic:
    id: str
    title: str
    aliases: list[str]
    answer: str
    related: list[str] = field(default_factory=list)
    example: Callable[[pd.DataFrame], str | None] | None = None


# ---- "in your data" examples ---------------------------------------------------


def _without_placeholder_zeros(df: pd.DataFrame) -> pd.DataFrame:
    """Examples shouldn't describe 'Glucose = 0' placeholders as real values."""
    from app.core.ml_guide import _hidden_zero_columns  # local: ml_guide is heavy

    cols = [c for c, _, _ in _hidden_zero_columns(df, _numeric(df))]
    if not cols:
        return df
    df = df.copy()
    df[cols] = df[cols].replace(0, np.nan)
    return df


def _numeric(df: pd.DataFrame) -> list[str]:
    return [c for c in df.select_dtypes("number").columns if df[c].nunique() > 2]


def _most_skewed(df: pd.DataFrame) -> str | None:
    cols = _numeric(df)
    if not cols:
        return None
    skew = df[cols].skew().abs().dropna()
    return str(skew.idxmax()) if len(skew) else None


def _ex_mean_median(df: pd.DataFrame) -> str | None:
    col = _most_skewed(df)
    if not col:
        return None
    s = df[col].dropna()
    return (f"In your data: '{col}' has mean {s.mean():.4g} and median {s.median():.4g}. "
            + ("They differ a lot because of a long tail, so the median is the better 'typical value' here."
               if abs(s.mean() - s.median()) > 0.1 * (s.std() or 1) else "They are close, so the values are fairly symmetric."))


def _ex_mode(df: pd.DataFrame) -> str | None:
    cats = [c for c in df.columns if df[c].dtype == object or df[c].nunique() <= 10]
    if not cats:
        return None
    col = cats[0]
    mode = df[col].mode(dropna=True)
    return f"In your data: the mode of '{col}' is {mode.iloc[0]!r}." if len(mode) else None


def _ex_std(df: pd.DataFrame) -> str | None:
    cols = _numeric(df)
    if not cols:
        return None
    col = cols[0]
    s = df[col].dropna()
    return f"In your data: '{col}' has mean {s.mean():.4g} and standard deviation {s.std():.4g}, so most values lie within about {s.mean() - s.std():.4g} to {s.mean() + s.std():.4g}."


def _ex_skew(df: pd.DataFrame) -> str | None:
    col = _most_skewed(df)
    return f"In your data: the most skewed column is '{col}' (skew {df[col].skew():.2f})." if col else None


def _ex_corr(df: pd.DataFrame) -> str | None:
    cols = _numeric(df)
    if len(cols) < 2:
        return None
    corr = df[cols].corr().abs()
    corr = corr.mask(np.eye(len(corr), dtype=bool)).stack()
    if corr.empty:
        return None
    pair = corr.idxmax()
    return f"In your data: the strongest pair is '{pair[0]}' and '{pair[1]}' (r = {df[pair[0]].corr(df[pair[1]]):.2f})."


def _ex_outliers(df: pd.DataFrame) -> str | None:
    best, share = None, 0.0
    for col in _numeric(df):
        s = df[col].dropna()
        q1, q3 = s.quantile([0.25, 0.75])
        iqr = q3 - q1
        if iqr > 0:
            sh = float(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).mean())
            if sh > share:
                best, share = col, sh
    return f"In your data: '{best}' has the most outliers by the 1.5 x IQR rule ({share:.1%} of values)." if best else None


def _ex_missing(df: pd.DataFrame) -> str | None:
    miss = df.isna().sum()
    miss = miss[miss > 0].sort_values(ascending=False)
    if miss.empty:
        return "In your data: no cells are empty, but check for placeholder values such as 0 or -1 (the ML Guide flags these)."
    return "In your data: " + ", ".join(f"'{c}' has {n}" for c, n in miss.head(3).items()) + " missing values. The Clean panel suggests a method for each."


# ---- the notes -----------------------------------------------------------------

TOPICS: list[Topic] = [
    Topic("mean", "Mean (average)", ["mean", "average", "arithmetic mean"],
          "The mean is the sum of the values divided by how many there are. It uses every value, so a few extreme values pull it toward them: "
          "in salaries, one millionaire raises the mean a lot. Use it for roughly symmetric data. For skewed data the median is usually the better summary.",
          ["median", "std", "skewness"], _ex_mean_median),
    Topic("median", "Median", ["median"],
          "The median is the middle value when the values are sorted (half are below, half above). Extreme values don't move it, so it is the "
          "safer 'typical value' for skewed data or data with outliers. That's also why median imputation is the usual default for filling missing numbers.",
          ["mean", "imputation", "outliers"], _ex_mean_median),
    Topic("mode", "Mode", ["mode", "most frequent value", "most common value"],
          "The mode is the most frequent value. It is the natural summary for categories (the most common city, for example), and filling missing "
          "categories with the mode is the standard simple imputation for categorical columns.",
          ["mean", "imputation"], _ex_mode),
    Topic("std", "Standard deviation and variance", ["standard deviation", "std", "variance", "spread"],
          "Standard deviation measures how spread out values are around the mean, in the same units as the data. Variance is its square. "
          "For bell-shaped data about 68% of values fall within 1 standard deviation of the mean and 95% within 2. StandardScaler divides by it.",
          ["mean", "standard_scaler", "normal"], _ex_std),
    Topic("normal", "Normal distribution", ["normal distribution", "gaussian", "bell curve"],
          "A normal (Gaussian) distribution is the symmetric bell curve: most values near the mean, fewer further out. Many statistics assume it, "
          "but most ML models (trees especially) don't need it. Check a histogram: a long tail on one side means the data is skewed, not normal.",
          ["skewness", "log_transform"]),
    Topic("skewness", "Skewness", ["skewness", "skew", "skewed", "long tail"],
          "Skewness says how lopsided a distribution is. Positive (right) skew means a long tail of large values, like income or house prices. "
          "Rule of thumb: |skew| > 1 is strongly skewed. Fixes for linear models: a log transform (np.log1p). Tree models don't care.",
          ["log_transform", "median", "outliers"], _ex_skew),
    Topic("correlation", "Correlation", ["correlation", "correlated", "pearson", "corr"],
          "Correlation (Pearson r, from -1 to 1) measures how strongly two numeric columns move together in a straight line. 0 means no linear relation, "
          "not necessarily no relation. Correlation is not causation. Very high correlation between two features (|r| > 0.9) means they carry overlapping information.",
          ["multicollinearity", "leakage"], _ex_corr),
    Topic("multicollinearity", "Multicollinearity", ["multicollinearity", "collinearity", "collinear"],
          "Multicollinearity is when features are strongly correlated with each other. It makes linear-model coefficients unstable and hard to interpret, "
          "though predictions can still be fine. Fixes: drop one of each pair, use Ridge regression, or PCA. Tree models are barely affected.",
          ["correlation", "regularization", "pca"]),
    Topic("outliers", "Outliers", ["outlier", "outliers", "iqr", "interquartile range"],
          "Outliers are values far from the rest. A common rule flags values below Q1 - 1.5 x IQR or above Q3 + 1.5 x IQR (IQR = Q3 - Q1). "
          "First check whether they are errors (age 200) or real (a very rich customer). Remove errors; for real ones use median, RobustScaler, "
          "clipping, or tree models, which are robust to them.",
          ["robust_scaler", "median", "skewness"], _ex_outliers),
    Topic("missing", "Missing values", ["missing value", "missing values", "missing data", "null", "nan", "null values", "nan values"],
          "Missing values are empty cells. Most sklearn models can't handle them, so you either drop them or fill them (imputation). Look out for "
          "disguised missing values too, such as 0 for blood pressure or -1 for age. Always fit the imputer on the training data only.",
          ["imputation", "knn_imputation"], _ex_missing),
    Topic("imputation", "Imputation (filling missing values)", ["imputation", "impute", "imputer", "fill missing", "fillna", "simpleimputer"],
          "Imputation fills missing values. Numbers: median (safe default, robust to outliers) or mean (fine for symmetric data). Categories: the "
          "mode, or a new 'Unknown' category if missingness may mean something. KNN imputation uses similar rows. Drop rows only when very few are missing. "
          "In sklearn: SimpleImputer(strategy='median') inside a Pipeline.",
          ["knn_imputation", "median", "mode", "leakage"], _ex_missing),
    Topic("knn_imputation", "KNN imputation", ["knn imputation", "knn imputer", "knnimputer"],
          "KNN imputation fills a missing value with the average of the k most similar rows (by the other numeric columns). It gives more realistic "
          "values than one number for everyone when columns are related, but it is slower and needs scaled features.",
          ["imputation", "knn"]),
    Topic("one_hot", "One-hot encoding", ["one hot encoding", "one-hot encoding", "one hot", "one-hot", "onehotencoder", "dummy variables", "get_dummies"],
          "One-hot encoding turns a category column into one 0/1 column per category (City = Pune becomes City_Pune = 1, others 0). Use it for categories "
          "with no order and not too many values (up to about 15). With many categories it creates too many columns; use target encoding instead.",
          ["label_encoding", "target_encoding", "encoding"]),
    Topic("label_encoding", "Label / ordinal encoding", ["label encoding", "labelencoder", "ordinal encoding", "ordinalencoder", "ordinal"],
          "Ordinal (label) encoding replaces each category with a number: Low = 0, Medium = 1, High = 2. Use it only when the categories have a real order, "
          "or for tree models. For unordered categories it invents a false order (Paris < Tokyo?) that misleads linear models. "
          "In sklearn, LabelEncoder is meant for the target column; use OrdinalEncoder for features.",
          ["one_hot", "encoding"]),
    Topic("target_encoding", "Target encoding", ["target encoding", "targetencoder", "mean encoding"],
          "Target encoding replaces each category with the average target value for that category (e.g. the churn rate per city). It handles columns "
          "with many categories in a single column. It must be learned inside cross-validation, or the target leaks into the features; sklearn's "
          "TargetEncoder does this for you.",
          ["one_hot", "leakage", "encoding"]),
    Topic("encoding", "Encoding categorical features", ["encoding", "encoder", "categorical encoding", "encode categorical", "categorical features"],
          "Models need numbers, so text categories must be encoded. Quick guide: no order and few values: one-hot. Natural order (small < medium < large): "
          "ordinal. Many values (cities, product IDs): target encoding. Two values: a single 0/1 column. Ask 'which encoder should I use?' to get this "
          "decided for every column of your dataset.",
          ["one_hot", "label_encoding", "target_encoding"]),
    Topic("scaling", "Feature scaling", ["feature scaling", "scaling", "scaler", "scale features", "scale data", "scale", "scaled", "normalization", "normalisation", "normalize",
                                          "standardization", "standardisation", "standardize", "normalization vs standardization"],
          "Scaling puts features on a similar range so no feature dominates just because of its units. Needed for: Logistic/Linear Regression, KNN, SVM, "
          "neural networks, PCA. Not needed for: decision trees, Random Forest, Gradient Boosting. Standardization (StandardScaler) gives mean 0, std 1; "
          "normalization (MinMaxScaler) squeezes values into 0 to 1. Fit the scaler on training data only.",
          ["standard_scaler", "minmax_scaler", "robust_scaler"]),
    Topic("standard_scaler", "StandardScaler", ["standardscaler", "standard scaler", "z score", "z-score"],
          "StandardScaler subtracts the mean and divides by the standard deviation, so each feature has mean 0 and std 1. It is the default choice for "
          "roughly symmetric features. Outliers distort the mean and std it uses; with many outliers prefer RobustScaler.",
          ["minmax_scaler", "robust_scaler", "scaling"]),
    Topic("minmax_scaler", "MinMaxScaler", ["minmaxscaler", "min max scaler", "minmax scaler", "min-max scaling", "min max scaling"],
          "MinMaxScaler rescales each feature to the 0 to 1 range using its minimum and maximum. Useful for neural networks and image pixels, or when you "
          "need bounded values. One extreme value squashes all the others into a tiny range, so it is sensitive to outliers.",
          ["standard_scaler", "robust_scaler", "scaling"]),
    Topic("robust_scaler", "RobustScaler", ["robustscaler", "robust scaler"],
          "RobustScaler centres on the median and divides by the IQR instead of the mean and std, so outliers barely affect how the other values are scaled. "
          "Use it for features with many outliers.",
          ["standard_scaler", "outliers", "scaling"]),
    Topic("log_transform", "Log transform", ["log transform", "log transformation", "log1p", "log scale"],
          "A log transform (np.log1p, which handles zeros) compresses large values, turning a long right tail into a more symmetric shape. Use it on "
          "positive, right-skewed features like income or counts, mainly for linear models. Trees don't need it.",
          ["skewness", "scaling"]),
    Topic("train_test_split", "Train / test split", ["train test split", "train/test split", "train_test_split", "test set", "training set", "validation set"],
          "Split the data before doing anything that learns from it: train on one part (often 80%), evaluate on the unseen rest (20%). The test score "
          "estimates performance on new data. For classification use stratify=y so both parts keep the class balance. Use a validation set or cross-validation for tuning.",
          ["cross_validation", "leakage", "overfitting"]),
    Topic("cross_validation", "Cross-validation", ["cross validation", "cross-validation", "k fold", "k-fold", "kfold", "cross_val_score"],
          "K-fold cross-validation splits the data into k parts, trains k times, each time testing on a different part, and averages the scores. It gives a "
          "more reliable estimate than one split, especially on small datasets. Use StratifiedKFold for classification. The ML Guide's baseline scores are 5-fold CV.",
          ["train_test_split", "overfitting"]),
    Topic("overfitting", "Overfitting and underfitting", ["overfitting", "overfit", "underfitting", "underfit"],
          "Overfitting: the model memorises the training data, including noise, so the training score is great but the test score is poor. Fixes: more data, "
          "simpler model, regularization, fewer features, early stopping. Underfitting: the model is too simple and scores poorly on both. Fixes: a more "
          "flexible model or better features. Compare training vs validation scores to tell them apart.",
          ["bias_variance", "regularization", "cross_validation"]),
    Topic("bias_variance", "Bias-variance trade-off", ["bias variance", "bias-variance", "bias and variance"],
          "Bias is error from a model that is too simple (underfitting); variance is error from a model that reacts too much to the particular training "
          "data (overfitting). Making a model more complex lowers bias but raises variance; the best model balances the two.",
          ["overfitting", "regularization"]),
    Topic("regularization", "Regularization (L1, L2)", ["regularization", "regularisation", "ridge", "lasso", "l1", "l2", "elastic net"],
          "Regularization adds a penalty for large coefficients to stop a model overfitting. L2 (Ridge) shrinks all coefficients; L1 (Lasso) can shrink "
          "some to exactly 0, which also selects features. In LogisticRegression, smaller C means stronger regularization.",
          ["overfitting", "linear_regression", "logistic_regression"]),
    Topic("leakage", "Data leakage", ["data leakage", "leakage", "target leakage", "leak"],
          "Leakage is when information that won't be available at prediction time sneaks into training, so test scores look great but the model fails in "
          "real use. Examples: a feature recorded after the outcome, fitting a scaler or imputer on all data before splitting, duplicates across train and "
          "test. Prevent it with a Pipeline fitted on training data only.",
          ["train_test_split", "target_encoding"]),
    Topic("imbalance", "Imbalanced classes", ["imbalanced", "imbalance", "class imbalance", "smote", "oversampling", "undersampling", "class_weight"],
          "Imbalance means one class is rare (e.g. 2% fraud). Accuracy becomes misleading: predicting 'not fraud' always scores 98%. Use F1, ROC-AUC or "
          "PR-AUC, stratified splits, and class_weight='balanced'. Oversampling (SMOTE) or undersampling can help; apply them to the training data only.",
          ["precision_recall", "roc_auc", "accuracy"]),
    Topic("accuracy", "Accuracy", ["accuracy"],
          "Accuracy is the share of predictions that are correct. It is fine when classes are balanced and errors cost the same, but misleading for "
          "imbalanced data: always predicting the majority class can score high while being useless.",
          ["precision_recall", "imbalance", "confusion_matrix"]),
    Topic("precision_recall", "Precision, recall and F1", ["precision", "recall", "f1", "f1 score", "f1-score", "sensitivity"],
          "Precision: of the cases predicted positive, how many really are (few false alarms). Recall: of the real positives, how many were found "
          "(few misses). F1 is their harmonic mean, one number balancing both. Prefer recall when misses are costly (disease screening) and precision when "
          "false alarms are costly (spam filters).",
          ["confusion_matrix", "roc_auc", "accuracy"]),
    Topic("confusion_matrix", "Confusion matrix", ["confusion matrix"],
          "A confusion matrix counts true positives, false positives, true negatives and false negatives. Every classification metric (accuracy, "
          "precision, recall, F1) is computed from it, and it shows which kind of mistake the model makes.",
          ["precision_recall", "accuracy"]),
    Topic("roc_auc", "ROC-AUC", ["roc auc", "roc-auc", "auc", "roc curve", "pr auc"],
          "ROC-AUC measures how well a model ranks positives above negatives, across all thresholds. 0.5 is random guessing, 1.0 is perfect. It doesn't "
          "depend on the threshold or on class balance, so it's a good main metric for binary problems. With very rare positives, also check PR-AUC.",
          ["precision_recall", "imbalance"]),
    Topic("regression_metrics", "MAE, RMSE and R²", ["mae", "rmse", "mse", "mean squared error", "mean absolute error", "r2", "r squared", "r-squared"],
          "MAE: the average absolute error, in the target's units (easy to explain). RMSE: like MAE, but punishes large errors more. R²: the share of "
          "variance explained (1 is perfect, 0 is no better than predicting the mean, negative is worse). Report MAE or RMSE together with R².",
          ["linear_regression", "classification_vs_regression"]),
    Topic("classification_vs_regression", "Classification vs regression", ["classification vs regression", "regression vs classification",
                                                                            "classification", "regression problem", "supervised learning"],
          "Both are supervised learning: you have a target column to predict. Classification predicts a category (yes/no, species), judged by F1 or ROC-AUC. "
          "Regression predicts a number (price, temperature), judged by MAE, RMSE or R². Unsupervised learning has no target (clustering, PCA). "
          "The ML Guide detects which one your target is.",
          ["accuracy", "regression_metrics", "kmeans"]),
    Topic("linear_regression", "Linear regression", ["linear regression", "linearregression", "ordinary least squares", "ols"],
          "Linear regression predicts a number as a weighted sum of the features. Fast and easy to interpret (each coefficient is an effect size), and a "
          "good baseline. It assumes straight-line relations, needs scaled features for regularization, and is hurt by outliers and collinearity. Use Ridge as the safe default.",
          ["regularization", "regression_metrics"]),
    Topic("logistic_regression", "Logistic regression", ["logistic regression", "logisticregression"],
          "Despite the name, logistic regression is a classification model: it predicts the probability of a class from a weighted sum of the features. "
          "Fast, interpretable, a strong baseline, and well-calibrated probabilities. Needs scaled features and assumes roughly linear effects.",
          ["linear_regression", "scaling", "regularization"]),
    Topic("decision_tree", "Decision tree", ["decision tree", "decisiontree"],
          "A decision tree asks a sequence of yes/no questions about features (Age > 50?) to reach a prediction. Easy to visualise and needs no scaling, "
          "but a single deep tree overfits badly. Limit max_depth, or use an ensemble (Random Forest, Gradient Boosting).",
          ["random_forest", "gradient_boosting", "overfitting"]),
    Topic("random_forest", "Random Forest", ["random forest", "randomforest", "bagging"],
          "A Random Forest trains many decision trees on random samples of rows and features and averages their votes. It is accurate, robust to outliers "
          "and unscaled features, hard to overfit, and gives feature importances. It is a great default for tabular data, but larger and slower than a linear model.",
          ["decision_tree", "gradient_boosting", "feature_importance"]),
    Topic("gradient_boosting", "Gradient boosting (XGBoost, LightGBM)", ["gradient boosting", "xgboost", "lightgbm", "catboost", "boosting",
                                                                         "histgradientboosting"],
          "Gradient boosting builds trees one after another, each correcting the errors of the previous ones. It is usually the most accurate choice on "
          "tabular data, but has more hyperparameters (learning rate, number of trees, depth) and can overfit on small data. HistGradientBoosting in "
          "sklearn handles missing values natively.",
          ["random_forest", "hyperparameter_tuning"]),
    Topic("knn", "K-nearest neighbours", ["k nearest neighbors", "k-nearest neighbors", "k nearest neighbours", "knn", "nearest neighbor", "nearest neighbour"],
          "KNN predicts from the k most similar training rows (majority vote or average). Simple and makes no assumptions, but slow on large data, "
          "sensitive to irrelevant features, and it needs scaled features because it measures distances.",
          ["scaling", "knn_imputation"]),
    Topic("svm", "Support vector machine", ["svm", "support vector machine", "svc", "svr"],
          "An SVM finds the boundary with the widest margin between classes; kernels (like RBF) let it draw curved boundaries. Strong on small and medium "
          "datasets with many features, but slow on large data and needs scaled features.",
          ["scaling", "logistic_regression"]),
    Topic("naive_bayes", "Naive Bayes", ["naive bayes", "gaussiannb", "multinomialnb"],
          "Naive Bayes applies Bayes' theorem assuming features are independent given the class. Very fast, works with little data, and is a classic for "
          "text classification. The independence assumption is rarely true, so its probabilities are often poorly calibrated.",
          ["logistic_regression"]),
    Topic("kmeans", "K-means clustering", ["k means", "k-means", "kmeans", "clustering", "cluster"],
          "K-means groups rows into k clusters by putting each row with the nearest cluster centre. It is unsupervised (no target). Scale features first, pick "
          "k with the elbow method or silhouette score, and expect round, similar-sized clusters.",
          ["pca", "scaling", "classification_vs_regression"]),
    Topic("pca", "PCA", ["pca", "principal component analysis", "dimensionality reduction"],
          "PCA combines correlated features into fewer new features (components) that keep most of the variance. It is useful for visualisation, speed and "
          "collinearity, but the components are hard to interpret. Scale features first.",
          ["multicollinearity", "scaling"]),
    Topic("feature_importance", "Feature importance", ["feature importance", "feature importances", "shap", "permutation importance"],
          "Feature importance says which features a model relies on most. Tree models offer it built-in (feature_importances_), but it is biased toward "
          "high-cardinality features. Permutation importance or SHAP values are more reliable and also explain single predictions.",
          ["random_forest", "feature_selection"]),
    Topic("feature_selection", "Feature selection", ["feature selection", "select features", "selectkbest", "rfe"],
          "Feature selection keeps the useful features and drops the rest, which reduces overfitting and speeds training. Options: drop constant or ID "
          "columns, drop one of each highly correlated pair, use L1 (Lasso), SelectKBest, or recursive feature elimination (RFE).",
          ["feature_importance", "regularization"]),
    Topic("hyperparameter_tuning", "Hyperparameter tuning", ["hyperparameter", "hyperparameters", "hyperparameter tuning", "gridsearchcv",
                                                             "randomizedsearchcv", "grid search"],
          "Hyperparameters are settings you choose before training (tree depth, learning rate, C). Tune them with GridSearchCV or RandomizedSearchCV, which "
          "try combinations with cross-validation. Tune on training data only, then report the final score on the untouched test set.",
          ["cross_validation", "overfitting"]),
    Topic("pipeline", "Scikit-learn Pipeline", ["pipeline", "columntransformer", "column transformer"],
          "A Pipeline chains preprocessing (imputer, scaler, encoder) and the model into one object, and ColumnTransformer applies different steps to "
          "different columns. Cross-validation and predictions then always apply the same steps, fitted on training data only, which prevents leakage. "
          "The ML Guide's starter code is built this way.",
          ["leakage", "scaling", "encoding"]),
    Topic("eda", "Exploratory data analysis (EDA)", ["eda", "exploratory data analysis"],
          "EDA is getting to know a dataset before modelling: column types, missing values, distributions, outliers, correlations, class balance. It decides "
          "how to clean and which models fit. This tool's Overview runs the basic EDA, and the ML Guide turns it into concrete next steps.",
          ["missing", "outliers", "correlation"]),
]

TOPIC_BY_ID = {t.id: t for t in TOPICS}

# "what does this mean?" asks for an explanation, not about the mean.
_MEANING = re.compile(r"\b(does|do|did|would|that|this|it)\s+(\w+\s+)?mean\b", re.IGNORECASE)


# "label vs one-hot encoding" names two encodings; "standard vs minmax
# scaler" two scalers. Spell out the shared word so each one matches.
_SHARED_NOUN = [
    (re.compile(r"\b(label|ordinal|one hot|target)\s+(vs|or|versus|and)\s+(?=[a-z ]*encod)"), r"\1 encoding \2 "),
    (re.compile(r"\b(standard|minmax|min max|robust)\s+(vs|or|versus|and)\s+(?=[a-z ]*scaler)"), r"\1 scaler \2 "),
]


def _normalise(text: str) -> str:
    text = _MEANING.sub(" ", text.lower())
    text = " " + re.sub(r"[^a-z0-9²]+", " ", text).strip() + " "
    for pattern, repl in _SHARED_NOUN:
        text = pattern.sub(repl, text)
    return text


_ALIASES = sorted(
    ((_normalise(a).strip(), t) for t in TOPICS for a in t.aliases),
    key=lambda pair: -len(pair[0]),
)


def match_topics(question: str) -> list[Topic]:
    """Topics named in the question, in the order they appear."""
    text = _normalise(question)
    taken: list[tuple[int, int]] = []
    found: list[tuple[int, Topic]] = []
    for alias, topic in _ALIASES:
        for m in re.finditer(rf"(?<= ){re.escape(alias)}(?= )", text):
            span = (m.start(), m.end())
            if any(a < span[1] and span[0] < b for a, b in taken):
                continue
            taken.append(span)
            if all(t.id != topic.id for _, t in found):
                found.append((m.start(), topic))
    found.sort(key=lambda pair: pair[0])
    return [t for _, t in found][:MAX_TOPICS]


def answer_concept(topics: list[Topic], df: pd.DataFrame | None = None) -> dict:
    """Notes for the matched topics, plus 'in your data' lines when possible."""
    parts, examples = [], []
    for t in topics:
        parts.append(f"**{t.title}**\n{t.answer}" if len(topics) > 1 else t.answer)
        if df is not None and t.example is not None:
            try:
                line = t.example(_without_placeholder_zeros(df))
            except Exception:  # noqa: BLE001 — an example must never break the answer
                line = None
            if line and line not in examples:
                examples.append(line)
    related_ids = [r for t in topics for r in t.related if r not in {x.id for x in topics}]
    related = list(dict.fromkeys(TOPIC_BY_ID[r].title for r in related_ids if r in TOPIC_BY_ID))[:4]
    return {
        "title": " vs ".join(t.title for t in topics),
        "answer": "\n\n".join(parts + examples),
        "related": related,
    }
