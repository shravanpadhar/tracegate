CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS runs (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at      timestamptz NOT NULL DEFAULT now(),
  trigger         text NOT NULL CHECK (trigger IN ('pr','push','nightly','manual','kaggle','playground','mutant')),
  git_sha         text,
  branch          text,
  pr_number       int,
  label           text,
  suite_version   text NOT NULL,
  prompt_version  text NOT NULL,
  agent_provider  text NOT NULL,
  agent_model     text NOT NULL,
  judge_model     text,
  mode            text NOT NULL CHECK (mode IN ('live','replay','replay-first')),
  n_cases         int NOT NULL,
  n_passed        int NOT NULL,
  n_errored       int NOT NULL DEFAULT 0,
  n_skipped       int NOT NULL DEFAULT 0,
  pass_rate       real NOT NULL,
  critical_pass_rate real,
  step_precision  real,
  step_recall     real,
  step_efficiency real,
  avg_steps       real,
  safety_violations int NOT NULL DEFAULT 0,
  live_calls      int NOT NULL DEFAULT 0,
  cached_calls    int NOT NULL DEFAULT 0,
  tokens_in       int, tokens_out int,
  duration_s      real,
  gate_status     text CHECK (gate_status IN ('pass','fail','inconclusive','n/a')),
  gate_reasons    jsonb NOT NULL DEFAULT '[]'
);
CREATE INDEX IF NOT EXISTS runs_branch_created ON runs (branch, created_at DESC);
CREATE INDEX IF NOT EXISTS runs_trigger_created ON runs (trigger, created_at DESC);

CREATE TABLE IF NOT EXISTS case_results (
  run_id          uuid REFERENCES runs(id) ON DELETE CASCADE,
  case_id         text NOT NULL,
  status          text NOT NULL CHECK (status IN ('passed','failed','errored','skipped_budget')),
  failure_type    text,
  tags            text[] NOT NULL DEFAULT '{}',
  critical        boolean NOT NULL DEFAULT false,
  final_ok        boolean,
  final_score     real,
  step_precision  real, step_recall real, step_efficiency real,
  n_steps         int, expected_steps int,
  final_answer    jsonb, expected_answer jsonb,
  judge           jsonb,
  latency_ms      int, tokens_in int, tokens_out int,
  -- additions to the spec schema, needed by the trace viewer
  question        text,
  llm_calls       jsonb NOT NULL DEFAULT '[]',
  stopped_reason  text,
  PRIMARY KEY (run_id, case_id)
);
CREATE INDEX IF NOT EXISTS case_results_failure ON case_results (run_id, failure_type);

CREATE TABLE IF NOT EXISTS steps (
  run_id   uuid REFERENCES runs(id) ON DELETE CASCADE,
  case_id  text NOT NULL,
  idx      int NOT NULL,
  tool     text NOT NULL,
  args     jsonb NOT NULL,
  result   jsonb,
  error    text,
  label    text NOT NULL,
  detail   text,
  latency_ms int,
  PRIMARY KEY (run_id, case_id, idx)
);

CREATE TABLE IF NOT EXISTS llm_cache (
  key         text PRIMARY KEY,
  provider    text NOT NULL,
  model       text NOT NULL,
  response    jsonb NOT NULL,
  created_at  timestamptz NOT NULL DEFAULT now(),
  hits        int NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS provider_usage (
  day       date NOT NULL,
  provider  text NOT NULL,
  model     text NOT NULL,
  calls     int NOT NULL DEFAULT 0,
  PRIMARY KEY (day, provider, model)
);

CREATE TABLE IF NOT EXISTS playground_usage (
  day      date NOT NULL,
  ip_hash  text NOT NULL,
  count    int NOT NULL DEFAULT 0,
  PRIMARY KEY (day, ip_hash)
);
