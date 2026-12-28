import { readFile, writeFile, mkdir } from "node:fs/promises";
import { createHash } from "node:crypto";
import type { Vehicle } from "@prisma/client";
import { bundledVehicles, originalVehicles } from "../lib/vehicles";
import { listingOnly, normalize } from "../lib/calc";
import { hybrid, estimateCurve, type Curve } from "../lib/engine";

const q = (xs: number[], p: number) => {
  const a = [...xs].sort((a, b) => a - b);
  const i = (a.length - 1) * p,
    l = Math.floor(i);
  return a[l] + (a[Math.ceil(i)] - a[l]) * (i - l);
};
const median = (xs: number[]) => q(xs, 0.5);
const round = (x: number) => Number(x.toFixed(4));
const unique = <T>(xs: T[]) => [...new Set(xs)];
const mean = (a: number[]) => a.reduce((s, v) => s + v, 0) / a.length;

type Row = {
  family: string;
  cc: number;
  rate: number;
  year: number | null;
  id: string;
};
type Point = { family: string; cc: number; rate: number };

function familyOf(v: Vehicle) {
  let model = normalize(v.model);
  if (v.kind === "bike") {
    model = model.replace(/^(ja\d+)(?=wave)|^(jk\d+)(?=lead)/, "");
    if (v.brand === "Suzuki" && model.includes("raider")) model = "raiderr150";
    if (v.brand === "Yamaha" && model === "r15") model = "yzfr15";
    if (v.brand === "Yamaha") model = model.replace(/^miogear/, "gear");
    // Pool marketing suffixes and displacement variants before splitting.
    const names = [
      "airblade",
      "wave",
      "exciter",
      "sirius",
      "jupiter",
      "lead",
      "winner",
      "blade",
      "gear",
      "nvx",
      "lexi",
      "freego",
      "mt15",
      "elegant",
      "future",
      "vario",
      "sh",
      "rebel",
      "cbr",
      "cb",
      "adv",
      "supercub",
      "transalp",
      "vision",
      "janus",
      "liberty",
      "pcx",
      "click",
      "scoopy",
      "sonic",
      "mxking",
      "miofino",
      "africatwin",
      "burgmanstreet",
      "satria",
      "starsr",
      "zoomerx",
      "mp3",
    ];
    model = names.find((s) => model.startsWith(s)) ?? model;
  } else {
    model = model.replace(/^series(\d)$/, "$1series").replace(/class$/, "");
    if (v.brand === "Toyota" && model === "prado") model = "landcruiser";
  }
  return normalize(v.brand) + "/" + model;
}
const sources = new Set([
  "vnexpress.net",
  "www.honda.com.vn",
  "yamaha-motor.com.vn",
  "www.toyota.com.vn",
  "wlassets.piaggio.com",
  "www.sym.com.vn",
  "medicar.vn",
  "bonbanh.com",
  "www.vr.org.vn",
]);
function reject(v: Vehicle) {
  if (
    !v.brand.trim() ||
    !v.model.trim() ||
    !["bike", "car"].includes(v.kind) ||
    !["Xăng", "Diesel"].includes(v.fuel)
  )
    return "invalidIdentity";
  if (
    v.year !== null &&
    (!Number.isInteger(v.year) || v.year < 1990 || v.year > 2026)
  )
    return "invalidYear";
  if (v.combined === null) return "missingTarget";
  // Launch articles do not establish a comparable mixed driving cycle.
  if (/^(press|launch)-/.test(v.id)) return "unspecifiedCycle";
  if (
    !v.source.startsWith("https://") ||
    !sources.has(new URL(v.source).hostname) ||
    listingOnly(v) ||
    v.id.startsWith("dk-")
  )
    return "unverifiedSource";
  if (!Number.isFinite(v.combined) || v.combined <= 0 || v.combined > 100)
    return "invalidRate";
  if (v.cc === null) return "missingDisplacement";
  if (
    !Number.isFinite(v.cc) ||
    v.cc < (v.kind === "bike" ? 30 : 300) ||
    v.cc > (v.kind === "bike" ? 2500 : 10000)
  )
    return "invalidDisplacement";
  if (hybrid(v)) return "hybrid";
  return null;
}
// Same family / cc: trim colours, repeated model years and copied rates
// should not make a frequently listed engine dominate the regression.
function collapse(rows: Row[]) {
  const blocks = new Map<string, Row[]>();
  for (const row of rows) {
    const key = row.family + ":" + row.cc;
    if (!blocks.has(key)) blocks.set(key, []);
    blocks.get(key)!.push(row);
  }
  return [...blocks.values()].map((block) => ({
    family: block[0].family,
    cc: block[0].cc,
    rate: median(unique(block.map((v) => v.rate))),
  }));
}
function families<T extends { family: string }>(rows: T[]) {
  const map = new Map<string, T[]>();
  for (const row of rows) {
    if (!map.has(row.family)) map.set(row.family, []);
    map.get(row.family)!.push(row);
  }
  return [...map.values()];
}
// Robust log-log regression via iteratively reweighted least squares.
// Each family starts with equal weight. Large residuals receive bounded influence.
function fit(points: Point[]): Curve {
  const groups = families(points);
  const samples = groups.flatMap((g) =>
    g.map((v) => ({ x: Math.log(v.cc), y: Math.log(v.rate), w: 1 / g.length })),
  );
  let intercept = 0,
    slope = 0;
  for (let i = 0; i < 25; i++) {
    let sum = 0,
      sx = 0,
      sy = 0,
      sxx = 0,
      sxy = 0;
    for (const { x, y, w } of samples) {
      const weight =
        i === 0
          ? w
          : w *
            Math.min(
              1,
              0.15 / Math.max(1e-8, Math.abs(y - intercept - slope * x)),
            );
      sum += weight;
      sx += weight * x;
      sy += weight * y;
      sxx += weight * x * x;
      sxy += weight * x * y;
    }
    slope = (sum * sxy - sx * sy) / (sum * sxx - sx * sx);
    intercept = (sy - slope * sx) / sum;
  }
  if (!Number.isFinite(slope + intercept))
    throw Error("Degenerate displacement distribution");
  // Estimate a multiplicative correction from independent families, not trims.
  const offsets = new Map<string, number[]>();
  for (const group of groups) {
    const brand = group[0].family.split("/")[0];
    const residual = median(
      group.map((p) => Math.log(p.rate) - intercept - slope * Math.log(p.cc)),
    );
    if (!offsets.has(brand)) offsets.set(brand, []);
    offsets.get(brand)!.push(residual);
  }
  const brandEffects = Object.fromEntries(
    [...offsets]
      .filter(([, xs]) => xs.length >= 4)
      .map(([brand, xs]) => [
        brand,
        (median(xs) * xs.length) / (xs.length + 4),
      ]),
  );
  return {
    neighbors: 5,
    useBrand: false,
    brandEffects,
    intercept,
    slope,
    engines: groups.map((g) => g.map((v) => v.cc)),
    rates: groups.map((g) => g.map((v) => v.rate)),
    localWeight: 0,
  };
}
// Select the blend only within the training portion. Outer test families
// contribute neither to the fitted rates nor to the choice of weight.
function selectCurve(points: Point[], legacy = false) {
  const candidates = (legacy ? [5] : [5, 11, 21]).flatMap((neighbors) =>
    (legacy ? [false] : [false, true]).flatMap((useBrand) =>
      (legacy ? [0, 0.5, 1] : [0, 0.25, 0.5, 0.75, 1]).map((localWeight) => ({
        neighbors,
        useBrand,
        localWeight,
      })),
    ),
  );
  const scores = candidates.map(() => [] as number[]);
  // Repeating an existing observation must not reshuffle the inner folds.
  const groups = families(points).sort((a, b) =>
    a[0].family < b[0].family ? -1 : a[0].family > b[0].family ? 1 : 0,
  );
  for (let i = 0; i < 4; i++) {
    const fitGroups = groups.filter((_, j) => j % 4 !== i);
    const curve = fit(fitGroups.flat());
    for (const group of groups.filter((_, j) => j % 4 === i)) {
      const brand = group[0].family.split("/")[0];
      for (const neighbors of unique(candidates.map((c) => c.neighbors))) {
        const pairs = group.flatMap((p) => {
          const result = estimateCurve({ ...curve, neighbors }, p.cc, brand);
          return result ? [{ ...result, actual: p.rate }] : [];
        });
        if (pairs.length)
          candidates.forEach(
            ({ neighbors: k, localWeight: w, useBrand }, j) => {
              if (k === neighbors)
                scores[j].push(
                  mean(
                    pairs.map((p) =>
                      Math.abs(
                        (p.trend * (1 - w) + p.local * w) *
                          (useBrand ? Math.exp(p.effect) : 1) -
                          p.actual,
                      ),
                    ),
                  ),
                );
            },
          );
      }
    }
  }
  const losses = scores.map((s) => (s.length ? mean(s) : Infinity));
  return {
    ...fit(points),
    ...candidates[losses.indexOf(Math.min(...losses))],
  };
}
function train(rows: Row[], original: Row[]) {
  const points = collapse(rows);
  const previous = collapse(original);
  const names = unique(rows.map((v) => v.family)).sort();
  const info = {
    rows: rows.length,
    points: points.length,
    families: names.length,
  };
  if (names.length < 30)
    return { report: { ...info, status: "insufficientFamilies" }, model: null };
  const splits = names.map((name) => ({
    name,
    fold:
      parseInt(
        createHash("sha256").update(name).digest("hex").slice(0, 8),
        16,
      ) % 5,
  }));
  const errors = [] as {
    family: string;
    abs: number;
    base: number;
    trend: number;
    near: number;
    logError: number;
    cc: number;
    actual: number;
    predicted: number;
  }[];
  const ageErrors: { family: string; abs: number; base: number }[] = [];
  const earlyErrors: typeof ageErrors = [];
  const paired: typeof ageErrors = [];
  const pairedOlder: typeof ageErrors = [];
  const folds = [];
  for (let i = 0; i < 5; i++) {
    const heldOut = new Set(
      splits.filter((s) => s.fold === i).map((s) => s.name),
    );
    const train = points.filter((v) => !heldOut.has(v.family));
    const test = points.filter((v) => heldOut.has(v.family));
    const curve = selectCurve(train);
    const oldCurve = selectCurve(
      previous.filter((p) => !heldOut.has(p.family)),
      true,
    );
    // Keep targets fixed even if new observations change a group's median.
    function compare(p: Point, target: typeof paired) {
      if (!heldOut.has(p.family)) return;
      const before = estimateCurve(oldCurve, p.cc);
      const after = estimateCurve(curve, p.cc, p.family.split("/")[0]);
      if (before && after)
        target.push({
          family: p.family,
          abs: Math.abs(p.rate - after.rate),
          base: Math.abs(p.rate - before.rate),
        });
    }
    for (const p of previous) compare(p, paired);
    for (const p of original) {
      if (p.year !== null && p.year >= 2006 && p.year <= 2018)
        compare(p, pairedOlder);
    }
    const baseline = median(
      families(train).map((g) => median(g.map((p) => p.rate))),
    );
    let accepted = 0;
    for (const p of test) {
      const prediction = estimateCurve(curve, p.cc, p.family.split("/")[0]);
      if (!prediction) continue;
      const predicted = prediction.rate;
      errors.push({
        family: p.family,
        abs: Math.abs(p.rate - predicted),
        base: Math.abs(p.rate - baseline),
        trend: Math.abs(p.rate - prediction.trend),
        near: Math.abs(p.rate - prediction.local),
        logError: Math.abs(Math.log(p.rate / predicted)),
        cc: p.cc,
        actual: p.rate,
        predicted: round(predicted),
      });
      accepted++;
    }
    for (const p of rows.filter(
      (v) => heldOut.has(v.family) && v.year !== null && v.year <= 2018,
    )) {
      const prediction = estimateCurve(curve, p.cc, p.family.split("/")[0]);
      if (prediction)
        (p.year! < 2006 ? earlyErrors : ageErrors).push({
          family: p.family,
          abs: Math.abs(p.rate - prediction.rate),
          base: Math.abs(p.rate - baseline),
        });
    }
    folds.push({
      testFamilies: [...heldOut],
      points: test.length,
      accepted,
      neighbors: curve.neighbors,
      useBrand: curve.useBrand,
      localWeight: curve.localWeight,
    });
  }
  const metrics = (e: { family: string; abs: number; base: number }[]) => {
    if (!e.length) return null;
    const grouped = families(e);
    return {
      testedFamilies: grouped.length,
      mae: round(mean(grouped.map((g) => mean(g.map((p) => p.abs))))),
      baseline: round(mean(grouped.map((g) => mean(g.map((p) => p.base))))),
    };
  };
  const result = metrics(errors);
  const comparison = (pairs: typeof paired) => {
    const result = metrics(pairs);
    return (
      result && {
        points: pairs.length,
        families: result.testedFamilies,
        beforeMAE: result.baseline,
        afterMAE: result.mae,
      }
    );
  };
  const approved =
    result &&
    result.testedFamilies >= 25 &&
    result.mae < result.baseline &&
    errors.length / points.length >= 0.5;
  const logError80 = errors.length
    ? round(
        q(
          errors.map((e) => e.logError),
          0.8,
        ),
      )
    : null;
  const model =
    approved && logError80 !== null
      ? { ...selectCurve(points), ...result, logError80 }
      : null;
  const trendMAE = metrics(errors.map((e) => ({ ...e, abs: e.trend })))?.mae;
  const nearestMAE = metrics(errors.map((e) => ({ ...e, abs: e.near })))?.mae;
  return {
    model,
    report: {
      ...info,
      status: model ? "referenceOnly" : "blocked",
      accepted: errors.length,
      coverage: round(errors.length / points.length),
      ...result,
      trendMAE,
      nearestMAE,
      neighbors: model?.neighbors,
      useBrand: model?.useBrand,
      localWeight: model?.localWeight,
      logError80,
      comparison: comparison(paired),
      comparison2006to2018: comparison(pairedOlder),
      years1990to2005: metrics(earlyErrors),
      years2006to2018: metrics(ageErrors),
      folds,
      worstErrors: errors
        .sort((a, b) => b.abs - a.abs)
        .slice(0, 8)
        .map((e) => ({
          family: e.family,
          cc: e.cc,
          actual: e.actual,
          predicted: e.predicted,
        })),
    },
  };
}
function prepare(vehicles: Vehicle[]) {
  const data = vehicles.sort((a, b) =>
    a.id < b.id ? -1 : a.id > b.id ? 1 : 0,
  );
  if (new Set(data.map((v) => v.id)).size !== data.length)
    throw Error("Duplicated vehicle IDs");
  const reasons: Record<string, number> = {};
  const quarantine: string[] = [];
  const groups: { bike: Row[]; car: Row[]; diesel: Row[] } = {
    bike: [],
    car: [],
    diesel: [],
  };
  for (const v of data) {
    const reason = reject(v);
    if (reason) {
      reasons[reason] = (reasons[reason] ?? 0) + 1;
      if (reason.startsWith("invalid")) quarantine.push(v.id);
      continue;
    }
    const key =
      v.kind === "bike" ? "bike" : v.fuel === "Diesel" ? "diesel" : "car";
    groups[key].push({
      id: v.id,
      family: familyOf(v),
      cc: Math.round(v.cc!),
      rate: v.combined!,
      year: v.id.startsWith("vr-") ? null : v.year,
    });
  }
  return { data, groups, reasons, quarantine };
}
async function main() {
  const { data, groups, reasons, quarantine } = prepare(
    await bundledVehicles(),
  );
  const old = prepare(await originalVehicles()).groups;
  const bike = train(groups.bike, old.bike),
    car = train(groups.car, old.car),
    diesel = train(groups.diesel, old.diesel);
  const fingerprint = createHash("sha256")
    .update(JSON.stringify(data))
    .digest("hex");
  const report = {
    fingerprint,
    records: data.length,
    reasons,
    quarantine,
    bike: bike.report,
    car: car.report,
    diesel: diesel.report,
  };
  const output = {
    "engine.json": JSON.stringify({ bike: bike.model, car: car.model }) + "\n",
    "evaluation.json": JSON.stringify(report, null, 2) + "\n",
  };
  await mkdir("models", { recursive: true });
  for (const [name, contents] of Object.entries(output)) {
    const path = "models/" + name;
    if (process.argv.includes("--check")) {
      if (
        (await readFile(path, "utf8").then((s) =>
          s.replaceAll("\r\n", "\n"),
        )) !== contents
      )
        throw Error("Outdated artifact: " + name);
    } else await writeFile(path, contents);
  }
  console.log({ records: data.length, reasons });
  console.table(
    [bike, car, diesel].map(({ report }) =>
      Object.fromEntries(
        Object.entries(report).filter(([, v]) => typeof v !== "object"),
      ),
    ),
  );
}
main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
