import "server-only";
import { neon } from "@neondatabase/serverless";

/** Read-only queries only. Returns null when no database is configured. */
export function getSql() {
  const url = process.env.DATABASE_URL_READONLY || process.env.DATABASE_URL;
  return url ? neon(url) : null;
}
