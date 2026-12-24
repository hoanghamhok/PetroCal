import { readFile } from "node:fs/promises";
import path from "node:path";
import type { Vehicle } from "@prisma/client";
import base from "../prisma/vehicles.json";

export async function originalVehicles(): Promise<Vehicle[]> {
  const data = await readFile(
    path.join(process.cwd(), "prisma", "catalog.json"),
    "utf8",
  );
  return [...base, ...(JSON.parse(data) as Vehicle[])];
}

type Update = Pick<Vehicle, "id" | "checked" | "source"> &
  Partial<
    Pick<
      Vehicle,
      "brand" | "model" | "cc" | "tank" | "combined" | "urban" | "extra"
    >
  >;

export async function bundledVehicles(): Promise<Vehicle[]> {
  const [original, json] = await Promise.all([
    originalVehicles(),
    readFile(path.join(process.cwd(), "prisma", "enrichment.json"), "utf8"),
  ]);
  const { additions, updates } = JSON.parse(json) as {
    additions: Vehicle[];
    updates: Update[];
  };
  const data = new Map(original.map((v) => [v.id, v]));
  const seen = new Set<string>();
  for (const patch of updates) {
    const v = data.get(patch.id);
    if (!v || seen.has(patch.id)) throw Error("Invalid update " + patch.id);
    seen.add(patch.id);
    if (
      (patch.brand || patch.model) &&
      !patch.source.startsWith(
        "https://www.vr.org.vn/contents/notice/Lists/Notice/Attachments/" +
          v.id.slice(3) +
          "/",
      )
    )
      throw Error("Missing registration document for " + patch.id);
    for (const field of ["cc", "tank", "combined", "urban", "extra"] as const) {
      if (field in patch && (v[field] !== null || (patch[field] ?? 0) <= 0))
        throw Error("Invalid " + field + " for " + v.id);
    }
    data.set(v.id, { ...v, ...patch });
  }
  for (const v of additions) {
    if (data.has(v.id)) throw Error("Duplicate vehicle " + v.id);
    data.set(v.id, v);
  }
  return [...data.values()];
}
