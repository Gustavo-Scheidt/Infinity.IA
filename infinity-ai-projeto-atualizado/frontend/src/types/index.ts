export type VersionStatus = "uploaded" | "extracting" | "analyzing" | "ready" | "failed";
export type SuggestionStatus = "pending" | "approved" | "rejected" | "stale";
export type Severity = "info" | "low" | "medium" | "high" | "critical";

export interface Version {
  id: number;
  project_id: number;
  number: number;
  filename: string;
  status: VersionStatus;
  error: string;
  stats: {
    added?: number;
    modified?: number;
    unchanged?: number;
    removed?: number;
    suggestions?: number;
    tips?: number;
    ai_provider?: string;
    ai_model?: string | null;
    ai_failures?: number;
    ai_error?: string | null;
    overview_status?: "ready" | "disabled" | "no_files" | "empty" | "failed";
    overview?: ProjectOverview | null;
  };
  created_at: string;
}

export interface OverviewItem {
  title: string;
  explanation: string;
  file_path: string | null;
}

export interface ProjectOverview {
  summary: string;
  files_reviewed: number;
  problems: OverviewItem[];
  recommendations: OverviewItem[];
}

export interface FileInfo {
  path: string;
  size: number;
  language: string;
  change: "added" | "modified" | "unchanged";
}

export interface VersionDetail extends Version {
  files: FileInfo[];
}

export interface Project {
  id: number;
  name: string;
  description: string;
  created_at: string;
  version_count: number;
  latest_version: Version | null;
}

export interface Suggestion {
  id: number;
  version_id: number;
  file_path: string;
  source: "static" | "ai" | "tip";
  rule: string;
  category: string;
  severity: Severity;
  title: string;
  explanation: string;
  line_start: number;
  line_end: number;
  original: string | null;
  replacement: string | null;
  status: SuggestionStatus;
  decided_at: string | null;
}

export interface ScoreVersion {
  version_id: number;
  number: number;
  status: VersionStatus;
  validation_status?: "passed" | "failed" | "blocked" | "invalidated" | null;
  score: number | null;
  score_after: number | null;
  grade?: string | null;
  grade_after?: string | null;
  files?: number;
  issues?: number;
  approved_fixes?: number;
  fixable?: number;
  by_severity?: Record<string, number>;
  by_category?: { category: string; count: number; penalty: number }[];
  worst_files?: { path: string; score: number; issues: number }[];
}

export interface ScoreData {
  current: ScoreVersion;
  history: Pick<ScoreVersion, "number" | "version_id" | "score" | "score_after">[];
}

export interface ValidationRun {
  id: number;
  version_id: number;
  status: "passed" | "failed" | "blocked" | "invalidated";
  duration_ms: number;
  created_at: string;
  summary: {
    total: number; passed: number; failed: number; blocked: number; files: string[];
    checks: { name: string; status: string; message: string; duration_ms?: number }[];
    findings: { file?: string; title?: string; message?: string; severity?: string; line?: number }[];
  };
}
