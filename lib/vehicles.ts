import { readFile } from "node:fs/promises";
import path from "node:path";
import type { Vehicle } from "@prisma/client";
import base from "../prisma/vehicles.json";

export async function bundledVehicles(): Promise<Vehicle[]> {
  const data = await readFile(
    path.join(process.cwd(), "prisma", "catalog.json"),
    "utf8",
  );
  return [...base, ...(JSON.parse(data) as Vehicle[])];
}
