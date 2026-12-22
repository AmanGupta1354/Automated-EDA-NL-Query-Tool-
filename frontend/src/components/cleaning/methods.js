/** Cleaning methods: labels and which column kinds they apply to. */
export const METHOD_LABELS = {
  zeros_to_nan: "Mark zeros as missing",
  mean: "Fill with mean",
  median: "Fill with median",
  knn: "KNN imputation (from similar rows)",
  mode: "Fill with mode (most frequent)",
  constant: "Fill with a constant",
  drop_rows: "Drop rows with missing values",
  drop_column: "Drop the whole column",
};

export const NUMERIC_METHODS = ["median", "mean", "knn", "constant", "drop_rows", "drop_column"];
export const CATEGORICAL_METHODS = ["mode", "constant", "drop_rows", "drop_column"];

export function methodLabel(method, value) {
  const label = METHOD_LABELS[method] ?? method;
  return method === "constant" && value != null && value !== "" ? `${label} ('${value}')` : label;
}
