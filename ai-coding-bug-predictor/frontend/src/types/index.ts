export type RiskLabel = "LOW" | "MEDIUM" | "HIGH";

export type AnalysisStatus =
  | "PENDING"
  | "INGESTING"
  | "ANALYZING"
  | "PREDICTING"
  | "DONE"
  | "FAILED";

export interface ContributingFactor {
  feature: string;
  label: string;
  shap_value: number;
}

export interface AnalysisCreated {
  analysis_id: string;
  status: AnalysisStatus;
}

export interface AnalysisStatusResponse {
  id: string;
  status: AnalysisStatus;
  source_type: string;
  source_ref: string;
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
  files_analyzed: number;
  overall_risk: RiskLabel | null;
  risk_counts: Record<RiskLabel, number> | null;
}

export interface FileSummary {
  id: string;
  path: string;
  extension: string;
  size_bytes: number;
  risk_label: RiskLabel;
  bug_probability: number;
  cyclomatic_complexity: number;
  loc: number;
  churn: number;
  commit_count: number;
  unique_authors: number;
}

export interface AnalysisFiles {
  total: number;
  files: FileSummary[];
}

export interface FileDetail {
  id: string;
  path: string;
  risk_label: RiskLabel;
  bug_probability: number;
  features: Record<string, number | string | null>;
  snippet: string;
  top_factors: ContributingFactor[];
}

export interface HeatmapNode {
  name: string;
  path: string;
  is_file: boolean;
  file_id: string | null;
  risk_label: RiskLabel | null;
  children: HeatmapNode[];
}

export interface FeatureImportance {
  feature: string;
  label: string;
  mean_abs_shap: number;
}

export interface ModelFeaturesResponse {
  features: FeatureImportance[];
}

export interface CandidateMetrics {
  accuracy: number | null;
  precision: number | null;
  recall: number | null;
  f1: number | null;
  roc_auc: number | null;
  pr_auc: number | null;
  confusion_matrix: number[][];
  n_examples: number;
  n_positive: number;
}

export interface ModelCandidate {
  name: string;
  val_metrics: CandidateMetrics;
}

export interface TrainingReport {
  dataset_size: number;
  train_size: number;
  val_size: number;
  test_size: number;
  warnings: string[];
  reliable: boolean;
  candidates: ModelCandidate[];
  selected_model: string;
  test_metrics: CandidateMetrics | null;
  feature_names: string[];
  trained_at: string;
}
