import "server-only";
import { getSql } from "./db";
import type { CaseDetail, CaseRow, Run, Step } from "./types";

// Every value is passed through a tagged template, so it is always a bound parameter.

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export const hasDatabase = () => getSql() !== null;

export async function listRuns(trigger: string | null, branch: string | null, limit = 200): Promise<Run[]> {
  const sql = getSql();
  if (!sql) return [];
  return (await sql`
    SELECT r.*, r.pass_rate - b.pass_rate AS delta
    FROM runs r
    LEFT JOIN LATERAL (
      SELECT pass_rate FROM runs b
      WHERE b.branch = 'main' AND b.trigger IN ('nightly', 'push') AND b.label IS DISTINCT FROM 'mixed'
        AND b.gate_status IN ('pass', 'n/a') AND b.n_skipped = 0 AND b.n_errored <= 0.05 * b.n_cases
        AND b.n_cases >= 100 AND b.created_at < r.created_at
      ORDER BY b.created_at DESC LIMIT 1
    ) b ON true
    WHERE ((${trigger}::text IS NULL AND r.trigger <> 'playground') OR r.trigger = ${trigger}::text)
      AND (${branch}::text IS NULL OR r.branch = ${branch}::text)
    ORDER BY r.created_at DESC
    LIMIT ${limit}`) as Run[];
}

export async function listBranches(): Promise<string[]> {
  const sql = getSql();
  if (!sql) return [];
  const rows = await sql`
    SELECT DISTINCT branch FROM runs WHERE branch IS NOT NULL AND trigger <> 'playground' ORDER BY branch`;
  return rows.map((r) => r.branch as string);
}

export async function getRun(id: string): Promise<Run | null> {
  const sql = getSql();
  if (!sql || !UUID.test(id)) return null;
  const rows = await sql`SELECT *, NULL::real AS delta FROM runs WHERE id = ${id}::uuid`;
  return (rows[0] as Run) ?? null;
}

export async function getCases(runId: string): Promise<CaseRow[]> {
  const sql = getSql();
  if (!sql || !UUID.test(runId)) return [];
  return (await sql`
    SELECT case_id, status, failure_type, tags, critical, n_steps, latency_ms
    FROM case_results WHERE run_id = ${runId}::uuid ORDER BY case_id`) as CaseRow[];
}

/** The healthy main run a given run should be compared against. */
export async function getBaselineId(runId: string): Promise<string | null> {
  const sql = getSql();
  if (!sql || !UUID.test(runId)) return null;
  const rows = await sql`
    SELECT b.id FROM runs r
    JOIN runs b ON b.created_at < r.created_at
    WHERE r.id = ${runId}::uuid AND b.branch = 'main' AND b.trigger IN ('nightly', 'push')
      AND b.label IS DISTINCT FROM 'mixed' AND b.gate_status IN ('pass', 'n/a') AND b.n_skipped = 0
      AND b.n_errored <= 0.05 * b.n_cases AND b.n_cases >= 100
    ORDER BY b.created_at DESC LIMIT 1`;
  return rows[0] ? String(rows[0].id) : null;
}

export async function getCase(runId: string, caseId: string): Promise<CaseDetail | null> {
  const sql = getSql();
  if (!sql || !UUID.test(runId)) return null;
  const rows = await sql`SELECT * FROM case_results WHERE run_id = ${runId}::uuid AND case_id = ${caseId}`;
  return (rows[0] as CaseDetail) ?? null;
}

export async function getSteps(runId: string, caseId: string): Promise<Step[]> {
  const sql = getSql();
  if (!sql || !UUID.test(runId)) return [];
  return (await sql`
    SELECT idx, tool, args, result, error, label, detail, latency_ms
    FROM steps WHERE run_id = ${runId}::uuid AND case_id = ${caseId} ORDER BY idx`) as Step[];
}

/** Full-suite runs on main, newest first. These drive the overview, trend and badge. */
export async function mainRuns(limit = 30): Promise<Run[]> {
  const sql = getSql();
  if (!sql) return [];
  return (await sql`
    SELECT *, NULL::real AS delta FROM runs
    WHERE branch = 'main' AND trigger IN ('nightly', 'push') AND n_cases >= 100
    ORDER BY created_at DESC LIMIT ${limit}`) as Run[];
}

export async function failureMix(runId: string): Promise<{ type: string; count: number }[]> {
  const sql = getSql();
  if (!sql || !UUID.test(runId)) return [];
  return (await sql`
    SELECT failure_type AS type, COUNT(*)::int AS count FROM case_results
    WHERE run_id = ${runId}::uuid AND status = 'failed'
    GROUP BY failure_type ORDER BY count DESC`) as { type: string; count: number }[];
}
