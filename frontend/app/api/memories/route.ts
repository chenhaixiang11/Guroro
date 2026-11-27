import { forward } from "@/app/api/_lib/backend";

export async function GET() {
  return forward("/api/memories");
}

export async function DELETE() {
  return forward("/api/memories", { method: "DELETE" });
}
