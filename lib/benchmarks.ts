import "server-only";
import { readFileSync } from "node:fs";
import path from "node:path";
import type { Calibration, ModelEntry, Mutants } from "./types";

export type Loaded<T> = { state: "ok"; data: T } | { state: "missing" } | { state: "invalid" };

function load<T>(name: string, valid: (d: unknown) => boolean): Loaded<T> {
  let text: string;
  try {
    text = readFileSync(path.join(process.cwd(), "benchmarks", name), "utf8");
  } catch {
    return { state: "missing" };
  }
  try {
    const data = JSON.parse(text);
    return valid(data) ? { state: "ok", data: data as T } : { state: "invalid" };
  } catch {
    return { state: "invalid" };
  }
}

const isObject = (d: unknown): d is Record<string, unknown> => typeof d === "object" && d !== null;

export const leaderboard = () =>
  load<{ models: ModelEntry[] }>("leaderboard.json", (d) => isObject(d) && Array.isArray(d.models));

export const calibration = () =>
  load<Calibration>("judge_calibration.json", (d) => isObject(d) && typeof d.kappa === "number" && isObject(d.confusion));

export const mutants = () => load<Mutants>("mutants.json", (d) => isObject(d) && isObject(d.results));
