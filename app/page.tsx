import { db } from "@/lib/db";
import { prices } from "@/lib/sync";
import vehicles from "@/prisma/vehicles.json";
import Home from "@/components/home";
export const dynamic = "force-dynamic";
export default async function Page() {
  const [list, board] = await Promise.all([
    db.vehicle
      .findMany({
        where: { id: { in: vehicles.map((v) => v.id) } },
        orderBy: [{ brand: "asc" }, { model: "asc" }],
      })
      .catch(() => []),
    prices(),
  ]);
  return (
    <Home
      vehicles={list.length ? list : vehicles}
      initial={board}
      maps={!!process.env.VIETMAP_API_KEY}
      assistant={!!process.env.ASSISTANT_URL}
    />
  );
}
