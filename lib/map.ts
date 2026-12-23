import { z } from "zod";
export const coord = z.tuple([
  z.number().min(-90).max(90),
  z.number().min(-180).max(180),
]);
export const requestSchema = z.discriminatedUnion("action", [
  z.object({
    action: z.literal("autocomplete"),
    text: z.string().trim().min(3).max(180),
  }),
  z.object({ action: z.literal("place"), refid: z.string().min(1).max(2000) }),
  z.object({
    action: z.literal("route"),
    points: coord.array().min(2).max(8),
    bike: z.boolean(),
  }),
]);
export type Point = z.infer<typeof coord>;
export type Path = {
  coords: Point[];
  km: number;
  minutes: number;
  congestion: number | null;
};
export function readRoute(data: unknown): Path {
  const {
    paths: [p],
  } = z
    .object({
      paths: z
        .array(
          z.object({
            time: z.number().nonnegative(),
            distance: z.number().positive(),
            points: z.object({
              coordinates: z.array(z.array(z.number()).min(2)).min(2),
            }),
            annotations: z.unknown().optional(),
          }),
        )
        .min(1),
    })
    .parse(data);
  const levels =
    JSON.stringify(p.annotations ?? []).match(
      /"(?:low|moderate|heavy|severe)"/g,
    ) ?? [];
  const scores = levels.map((n) =>
    ['"low"', '"moderate"', '"heavy"', '"severe"'].indexOf(n),
  );
  return {
    coords: p.points.coordinates.map(([lng, lat]) => coord.parse([lat, lng])),
    km: p.distance / 1000,
    minutes: Math.ceil(p.time / 60000),
    congestion: scores.length
      ? Math.round(scores.reduce((a, b) => a + b, 0) / scores.length) + 1
      : null,
  };
}
