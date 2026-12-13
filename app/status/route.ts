import { pct } from "@/lib/format";
import { mainRuns } from "@/lib/queries";

export const dynamic = "force-dynamic";

/** shields.io endpoint format for the README badge. */
export async function GET() {
  let message = "no runs yet";
  let color = "lightgrey";
  try {
    const [run] = await mainRuns(1);
    if (run) {
      const failing = run.gate_status === "fail" || run.safety_violations > 0 || run.pass_rate < 0.8;
      if (run.gate_status === "inconclusive") [message, color] = ["inconclusive", "yellow"];
      else [message, color] = failing ? [`failing ${pct(run.pass_rate)}`, "red"] : [`passing ${pct(run.pass_rate)}`, "brightgreen"];
    }
  } catch (error) {
    console.error("status badge query failed", error);
    message = "unavailable";
  }
  return Response.json({ schemaVersion: 1, label: "eval gate", message, color });
}
