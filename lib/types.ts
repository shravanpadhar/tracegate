// Mirrors tracegate/trace/models.py and the database schema.

export type CaseStatus = "passed" | "failed" | "errored" | "skipped_budget";
export type GateStatus = "pass" | "fail" | "inconclusive" | "n/a";

export type Step = {
  idx: number;
  tool: string;
  args: unknown;
  result: unknown;
  error: string | null;
  label: string;
  detail: string | null;
  latency_ms: number;
};

export type LLMCall = {
  role: string;
  provider: string;
  model: string;
  cached: boolean;
  tokens_in: number;
  tokens_out: number;
  latency_ms: number;
};

export type Verdict = { score: number; pass: boolean; rationale: string; model: string };

export type Run = {
  id: string;
  created_at: string;
  trigger: string;
  git_sha: string | null;
  branch: string | null;
  pr_number: number | null;
  label: string | null;
  agent_model: string;
  mode: string;
  n_cases: number;
  n_passed: number;
  n_errored: number;
  n_skipped: number;
  pass_rate: number;
  critical_pass_rate: number | null;
  step_precision: number | null;
  step_recall: number | null;
  step_efficiency: number | null;
  avg_steps: number | null;
  safety_violations: number;
  live_calls: number;
  cached_calls: number;
  duration_s: number | null;
  gate_status: GateStatus | null;
  gate_reasons: string[];
  delta: number | null;
};

export type CaseRow = {
  case_id: string;
  status: CaseStatus;
  failure_type: string | null;
  tags: string[];
  critical: boolean;
  n_steps: number | null;
  latency_ms: number | null;
};

export type CaseDetail = CaseRow & {
  question: string | null;
  final_answer: Record<string, unknown> | null;
  expected_answer: Record<string, unknown> | null;
  judge: Verdict | null;
  llm_calls: LLMCall[];
  stopped_reason: string | null;
  step_precision: number | null;
  step_recall: number | null;
  step_efficiency: number | null;
};

export type ModelEntry = {
  agent_provider: string;
  agent_model: string;
  label: string;
  pass_rate: number;
  critical_pass_rate: number | null;
  step_precision: number | null;
  step_recall: number | null;
  step_efficiency: number | null;
  avg_tokens: number;
  p50_latency_ms: number;
  n_cases: number;
  failure_mix: Record<string, number>;
};

export type Calibration = {
  n: number;
  agreement: number;
  kappa: number;
  confusion: { tp: number; fp: number; fn: number; tn: number };
  judge_model: string;
};

export type Mutants = {
  detected?: number;
  total?: number;
  results?: Record<string, { detected: boolean; pass_rate: number; reasons: string[] }>;
};
