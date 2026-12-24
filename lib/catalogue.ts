import type { Vehicle } from "@prisma/client";
import { normalize } from "./calc";

const aliases: Record<string, string[]> = {
  airblade: ["ab"],
  exciter: ["ex"],
  wavealpha: ["wavea"],
  shmode: ["shm"],
  mercedesbenz: ["mec", "merc"],
  landcruiser: ["lc"],
};

export function buildIndex(vehicles: Vehicle[]) {
  return (
    vehicles
      // Malformed legacy listings with year 0 carry truncated trim names.
      .filter(
        (v) => v.year === null || (Number.isInteger(v.year) && v.year > 0),
      )
      .map((vehicle) => {
        const brand = normalize(vehicle.brand);
        const model = normalize(vehicle.model.replaceAll("α", "alpha"));
        const version = normalize(vehicle.version || "");
        const keys = Object.keys(aliases)
          .filter((k) => model.startsWith(k) || brand === k)
          .flatMap((k) =>
            aliases[k].map(
              (a) =>
                a + (brand === k ? model : model.slice(k.length)) + version,
            ),
          );
        return {
          vehicle,
          brand,
          model,
          version,
          keys,
          full: brand + model + version,
        };
      })
      .sort(
        (a, b) =>
          priority(b.vehicle) - priority(a.vehicle) ||
          (b.vehicle.year || 0) - (a.vehicle.year || 0) ||
          a.full.localeCompare(b.full),
      )
  );
}

function priority(v: Vehicle) {
  if (v.combined === null) return v.cc === null ? -1 : 0;
  if (v.id.startsWith("vr-")) return 1;
  return /^(bb|vb|vc)-/.test(v.id) ? 2 : 3;
}

export type Results = {
  vehicles: Vehicle[];
  brands: string[];
  years: string[];
  total: number;
  fallback?: boolean;
};
export const pageSize = 40;
export function searchVehicles(
  index: ReturnType<typeof buildIndex>,
  kind: string,
  query: string,
  brand = "",
  year = "",
  offset = 0,
  limit = pageSize,
  tryOtherKind = true,
): Results {
  const terms = query.trim().split(/\s+/).map(normalize).filter(Boolean);
  // Peugeot 2008 is a model name even if a separate year is supplied.
  const modelNumber =
    terms.includes("peugeot") || brand === "Peugeot"
      ? terms.indexOf("2008")
      : -1;
  const yr = terms.findIndex(
    (t, i) => i !== modelNumber && /^(?:199\d|20\d\d)$/.test(t),
  );
  const explicitYear = terms[yr];
  const words = terms.filter((_, i) => i !== yr);
  const phrase = words.join("");
  const brands = new Set<string>(),
    years = new Set<string>();
  const results: { vehicle: Vehicle; score: number }[] = [];
  for (const entry of index) {
    const { vehicle: v, model, keys, full, version } = entry;
    if (v.kind !== kind) continue;
    brands.add(v.brand);
    if (brand && v.brand !== brand) continue;
    if (v.year) years.add(String(v.year));
    if (year && !String(v.year).startsWith(year)) continue;
    if (explicitYear && String(v.year) !== explicitYear) continue;
    let score = 0;
    if (phrase) {
      if (
        model === phrase ||
        model + version === phrase ||
        entry.brand + model === phrase ||
        full === phrase
      )
        score = 6;
      else if (model.startsWith(phrase) || full.startsWith(phrase)) score = 5;
      else if (keys.some((k) => k.startsWith(phrase))) score = 4;
      else if (
        words.every(
          (w) => full.includes(w) || keys.some((k) => k.startsWith(w)),
        )
      )
        score = 2;
      else continue;
      if (v.combined !== null) score += 3;
      else if (v.cc !== null) score += 1;
    }
    results.push({ vehicle: v, score });
  }
  if (phrase) results.sort((a, b) => b.score - a.score);
  if (
    !results.length &&
    !year &&
    !brand &&
    phrase.length >= 2 &&
    tryOtherKind
  ) {
    const other = kind === "car" ? "bike" : "car";
    const alternate = searchVehicles(
      index,
      other,
      query,
      "",
      "",
      offset,
      limit,
      false,
    );
    if (alternate.total)
      return {
        ...alternate,
        brands: [...brands].sort(),
        years: [...years].sort().reverse(),
      };
  }
  return {
    vehicles: results.slice(offset, offset + limit).map((r) => r.vehicle),
    total: results.length,
    brands: [...brands].sort((a, b) => a.localeCompare(b, "vi")),
    years: [...years].sort().reverse(),
  };
}
