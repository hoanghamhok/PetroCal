import type { Vehicle } from "@prisma/client";

export interface Curve {
  intercept: number;
  slope: number;
  // One list of observed displacements per family, independent of trim count.
  engines: number[][];
  rates: number[][];
  localWeight: number;
  neighbors: number;
  brandEffects: Record<string, number>;
  useBrand: boolean;
}
export interface EngineModel extends Curve {
  logError80: number;
  mae: number;
  baseline: number;
  testedFamilies: number;
}

export function hybrid(v: Pick<Vehicle, "model" | "version">) {
  return /hybrid|hev|e[- ]?power|\d{3}hL?\b|\d{2}e\b|iPerformance|plug[- ]?in|e-tron|e:smart/i.test(
    v.model + " " + (v.version ?? ""),
  );
}
export function estimateCurve(curve: Curve, cc: number, brand = "") {
  if (!Number.isFinite(cc) || cc <= 0) return null;
  if (
    !curve.engines.some((g) => g.some((x) => x <= cc)) ||
    !curve.engines.some((g) => g.some((x) => x >= cc))
  )
    return null;
  const support = curve.engines.filter((engines) =>
    engines.some((x) => Math.abs(x - cc) <= cc * 0.2),
  ).length;
  if (support < 4) return null;
  const trend = Math.exp(curve.intercept + curve.slope * Math.log(cc));
  // Each family casts one vote. Include all ties at the chosen cutoff.
  const near = curve.engines
    .map((sizes, i) => {
      const distances = sizes.map((x) => Math.abs(x - cc));
      const distance = Math.min(...distances);
      const tied = curve.rates[i].filter((_, j) => distances[j] === distance);
      return { distance, rate: tied.reduce((a, b) => a + b, 0) / tied.length };
    })
    .sort((a, b) => a.distance - b.distance);
  const limit = Math.min(
    cc * 0.2,
    near[curve.neighbors - 1]?.distance ?? Infinity,
  );
  const votes = near
    .filter((n) => n.distance <= limit)
    .map((n) => n.rate)
    .sort((a, b) => a - b);
  const local =
    (votes[Math.floor((votes.length - 1) / 2)] +
      votes[Math.floor(votes.length / 2)]) /
    2;
  const effect = Object.hasOwn(curve.brandEffects, brand)
    ? curve.brandEffects[brand]
    : 0;
  return {
    rate:
      (trend * (1 - curve.localWeight) + local * curve.localWeight) *
      (curve.useBrand ? Math.exp(effect) : 1),
    effect,
    support,
    trend,
    local,
  };
}

export function benchmark(model: EngineModel | null, cc: number, brand = "") {
  if (!model || model.mae >= model.baseline || model.testedFamilies < 25)
    return null;
  const estimate = estimateCurve(model, cc, brand);
  if (!estimate) return null;
  const factor = Math.exp(model.logError80);
  return {
    ...estimate,
    low: estimate.rate / factor,
    high: estimate.rate * factor,
  };
}

// Both cost at fixed distance and range at fixed budget have the same
// multiplicative error band, with the endpoints reversed for range.
export function referenceBand(value: number, model: EngineModel | null) {
  if (!model || !Number.isFinite(value) || value <= 0) return null;
  const factor = Math.exp(model.logError80);
  return { low: value / factor, high: value * factor };
}
