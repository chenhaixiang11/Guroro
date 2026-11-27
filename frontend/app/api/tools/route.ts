import { forward } from "@/app/api/_lib/backend";

export async function GET() {
  return forward("/api/tools");
}
