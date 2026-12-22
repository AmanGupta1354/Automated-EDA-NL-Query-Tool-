/**
 * The execution pipeline shown on the landing page. The results come from a
 * Grove run on a Pima-style diabetes CSV (768 rows).
 */
export const PIPELINE = [
  { id: "drop", label: "Drop file", result: "diabetes.csv / 768 rows x 9 cols" },
  { id: "profile", label: "Profile", result: "types, ranges, histograms" },
  { id: "checks", label: "Checks", result: "5 cols use 0 for 'missing'" },
  { id: "clean", label: "Clean", result: "zeros -> NaN, median fill" },
  { id: "encode", label: "Encode", result: "5 StandardScaler, 3 log1p" },
  { id: "train", label: "Train", result: "4 models, 5-fold CV" },
  { id: "answer", label: "Answer", result: "Logistic Reg. ROC-AUC 0.76" },
];

export const STORY = [
  "You open a CSV.",
  "Nine columns. No idea where to start.",
  "Grove profiles every column.",
  "It spots zeros that really mean 'missing'.",
  "It picks the encoder and scaler for each feature.",
  "It trains four baselines and shows which one wins.",
  "Then it answers your questions, in plain English.",
];
