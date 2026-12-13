import Link from "next/link";
import { EmptyState } from "@/components/ui";

export default function NotFound() {
  return (
    <>
      <h1>404</h1>
      <EmptyState title="That page or run does not exist.">
        <Link className="link" href="/runs">See all runs</Link>
      </EmptyState>
    </>
  );
}
