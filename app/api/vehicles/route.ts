import { db } from "@/lib/db";
import { bundledVehicles } from "@/lib/vehicles";
import { buildIndex, searchVehicles } from "@/lib/catalogue";
import base from "@/prisma/vehicles.json";

async function load() {
  const rows = await db.vehicle.findMany().catch(() => []);
  if (rows.length > base.length) return buildIndex(rows);
  const all = await bundledVehicles();
  return buildIndex([
    ...new Map([...all, ...rows].map((v) => [v.id, v])).values(),
  ]);
}

let cache: ReturnType<typeof load> | undefined;
let expires = 0;
export async function GET(request: Request) {
  const params = new URL(request.url).searchParams;
  if (!cache || Date.now() >= expires) {
    expires = Date.now() + 300_000;
    cache = load().catch((error) => {
      cache = undefined;
      throw error;
    });
  }
  const index = await cache;
  const id = params.get("id");
  if (id)
    return Response.json(
      index.find((x) => x.vehicle.id === id)?.vehicle ?? null,
    );
  const kind = params.get("kind") === "car" ? "car" : "bike";
  const offset = Math.max(0, Math.floor(Number(params.get("offset")) || 0));
  return Response.json(
    searchVehicles(
      index,
      kind,
      params.get("q")?.slice(0, 90) ?? "",
      params.get("brand") ?? "",
      params.get("year") ?? "",
      offset,
    ),
  );
}
