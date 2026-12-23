import { z } from "zod";
import { coord, readRoute, requestSchema } from "@/lib/map";
let windowStart = 0,
  count = 0;
const error = (status: number) =>
  Response.json({ error: "Không thể truy vấn bản đồ." }, { status });
export async function POST(req: Request) {
  const key = process.env.VIETMAP_API_KEY;
  if (!key) return error(503);
  if (
    req.headers.get("sec-fetch-site") === "cross-site" ||
    !req.headers.get("content-type")?.includes("application/json")
  )
    return error(403);
  const parsed = requestSchema.safeParse(await req.json().catch(() => null));
  if (!parsed.success) return error(400);
  if (Date.now() - windowStart > 60000) {
    windowStart = Date.now();
    count = 0;
  }
  if (++count > 90) return error(429);
  const input = parsed.data;
  const url = new URL("https://maps.vietmap.vn/api/" + input.action + "/v4");
  const q = url.searchParams;
  q.set("apikey", key);
  if (input.action === "autocomplete") q.set("text", input.text);
  else if (input.action === "place") q.set("refid", input.refid);
  else {
    input.points.forEach((p) => q.append("point", p.join(",")));
    q.set("vehicle", input.bike ? "motorcycle" : "car");
    q.set("points_encoded", "false");
    q.set("annotations", "congestion");
    q.set("time", new Date().toISOString());
    q.set("alternative", "true");
  }
  try {
    const res = await fetch(url, {
      signal: AbortSignal.timeout(12000),
      cache: "no-store",
    });
    if (!res.ok) return error(502);
    const data = await res.json();
    if (input.action === "place")
      return Response.json(coord.parse([data.lat, data.lng]));
    if (input.action === "autocomplete")
      return Response.json(
        z
          .array(z.object({ display: z.string(), ref_id: z.string() }))
          .parse(data)
          .slice(0, 5),
      );
    const paths = z.array(z.unknown()).min(1).parse(data.paths);
    return Response.json(
      paths.slice(0, 4).map((p) => readRoute({ paths: [p] })),
    );
  } catch {
    return error(502);
  }
}
