"use client";
import { useEffect, useState, type ReactNode } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import {
  ArrowDownRight,
  Check,
  MapPin,
  Tags,
  ArrowUpRight,
  Copy,
  ExternalLink,
  Minus,
  Plus,
  Search,
  Share2,
  X,
} from "lucide-react";
import type { Vehicle } from "@prisma/client";
import {
  dateVN,
  provinces,
  regionSource,
  timeVN,
  zoneOf,
  type Board,
} from "@/lib/prices";
import { fmt, money, split, vehicleYear } from "@/lib/calc";
import { buildIndex, searchVehicles, type Results } from "@/lib/catalogue";
import { YearFilter } from "./ui/year-filter";
import { Choice, SearchChoice } from "./ui/choice";
import { Button } from "./ui/button";
export function Modal({
  heading,
  close,
  children,
  wide = false,
}: {
  heading: string;
  close: () => void;
  children: ReactNode;
  wide?: boolean;
}) {
  return (
    <Dialog.Root
      open
      onOpenChange={(v) => {
        if (!v) close();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="overlay" />
        <Dialog.Content
          aria-describedby={undefined}
          className={"modal " + (wide ? "wide" : "")}
        >
          <div className="between mb-5 sheetHead">
            <Dialog.Title className="text-xl font-bold">{heading}</Dialog.Title>
            <Dialog.Close asChild>
              <Button aria-label="Đóng" variant="ghost" size="icon">
                <X />
              </Button>
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
export function Change({ n }: { n: number }) {
  const Icon = n < 0 ? ArrowDownRight : n > 0 ? ArrowUpRight : Minus;
  return (
    <small className={n > 0 ? "rise delta" : "delta"}>
      <Icon size={14} />
      {fmt(Math.abs(n))}
    </small>
  );
}
function Zones({
  zone,
  choose,
}: {
  zone: number | null;
  choose: (z: number) => void;
}) {
  return (
    <div className="segmented">
      {[0, 1].map((i) => (
        <button key={i} aria-pressed={i === zone} onClick={() => choose(i)}>
          Vùng {i + 1}
        </button>
      ))}
    </div>
  );
}
export function PriceList({
  board,
  zone,
  choose,
}: {
  board: Board;
  zone: number;
  choose: (z: number) => void;
}) {
  return (
    <>
      <Zones zone={zone} choose={choose} />
      {board.warning && <p className="warning">{board.warning}</p>}
      {board.rates.map((r) => (
        <div className="between listrow" key={r.name}>
          <span>{r.name}</span>
          <div className="inline-flex items-center gap-3">
            <b>{money(r.prices[zone])}</b>
            <Change n={r.changes[zone]} />
          </div>
        </div>
      ))}
      <p className="note mt-4">
        Giá theo lít và mức thay đổi so với kỳ trước.{" "}
        {board.day && "Áp dụng từ " + dateVN(board.day) + ". "}
        {board.checked && "Kiểm tra lúc " + timeVN(board.checked) + "."}
      </p>
      <div className="links">
        <a href={board.source} target="_blank" rel="noreferrer">
          WebGia <ExternalLink />
        </a>
        {board.official && (
          <a href={board.official} target="_blank" rel="noreferrer">
            Thông cáo Petrolimex <ExternalLink />
          </a>
        )}
      </div>
    </>
  );
}
export function Region({
  place,
  zone,
  apply,
}: {
  place: string;
  zone: number;
  apply: (p: string, z: number) => void;
}) {
  const [p, setP] = useState(place),
    [z, setZ] = useState<number | null>(zone);
  return (
    <div className="stack">
      <SearchChoice
        label="Tỉnh / Thành phố"
        value={p}
        icon={<MapPin />}
        items={provinces.map((label) => {
          const index = zoneOf(label);
          return {
            label,
            value: label,
            detail: index === null ? "Vùng 1 / 2" : "Vùng " + (index + 1),
          };
        })}
        onChange={(place) => {
          setP(place);
          setZ(zoneOf(place));
        }}
      />
      <Zones zone={z} choose={setZ} />
      <p className="note">
        {zoneOf(p) === null
          ? "Địa phương này có cả hai vùng giá. Hãy chọn theo điểm bán."
          : "Đã gợi ý vùng theo tỉnh, thành phố."}{" "}
        Đảo thuộc Vùng 2. Giá tại cửa hàng có thể thấp hơn mức công bố.
      </p>
      <a className="link" href={regionSource} target="_blank" rel="noreferrer">
        Xem phân vùng Petrolimex <ExternalLink size={14} />
      </a>
      <Button
        disabled={z === null}
        onClick={() => {
          if (z !== null) apply(p, z);
        }}
      >
        Áp dụng
      </Button>
    </div>
  );
}
export function Catalogue({
  vehicles,
  selected,
  kind,
  select,
  manual,
}: {
  vehicles: Vehicle[];
  selected: string;
  kind: string;
  select: (v: Vehicle) => void;
  manual: (kind: "car" | "bike") => void;
}) {
  const [q, query] = useState(""),
    [type, setType] = useState(kind),
    [brand, setBrand] = useState(""),
    [year, setYear] = useState("");
  const filter = new URLSearchParams({ q, kind: type, brand, year }).toString();
  const [page, setPage] = useState({ filter, offset: 0 });
  const offset = page.filter === filter ? page.offset : 0;
  const [data, setData] = useState<(Results & { filter: string }) | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(
      async () => {
        try {
          const r = await fetch(
            "/api/vehicles?" + filter + "&offset=" + offset,
            { signal: controller.signal },
          );
          if (!r.ok) throw Error();
          const results: Results = await r.json();
          if (!controller.signal.aborted)
            setData((previous) => ({
              ...results,
              filter,
              vehicles:
                offset && previous?.filter === filter
                  ? [...previous.vehicles.slice(0, offset), ...results.vehicles]
                  : results.vehicles,
            }));
        } catch {
          if (!controller.signal.aborted) {
            const base = buildIndex(vehicles);
            const result = searchVehicles(
              base,
              type,
              q,
              brand,
              year,
              0,
              base.length,
            );
            setData({ ...result, filter, fallback: true });
          }
        }
      },
      q ? 120 : 0,
    );
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [filter, offset, vehicles, type, q, brand, year]);
  const loading = data?.filter !== filter;
  const matching = loading ? [] : data.vehicles;
  return (
    <div className="stack">
      <div className="segmented">
        {["bike", "car"].map((x, i) => (
          <button
            key={x}
            aria-pressed={x === type}
            onClick={() => {
              setType(x);
              setBrand("");
              setYear("");
              setPage({ filter: "", offset: 0 });
              query("");
            }}
          >
            {i ? "Ô tô" : "Xe máy"}
          </button>
        ))}
      </div>
      <div className="control">
        <Search />
        <input
          aria-label="Tìm kiếm xe"
          placeholder={
            type === "bike"
              ? "Tên xe, đời xe, ví dụ AB 2019"
              : "Tên xe, đời xe, ví dụ Innova 2006"
          }
          maxLength={90}
          type="search"
          enterKeyHint="search"
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.nativeEvent.isComposing) {
              if (matching.length === 1) select(matching[0]);
              else e.currentTarget.blur();
            }
          }}
          value={q}
          onChange={(e) => {
            setPage({ filter: "", offset: 0 });
            query(e.target.value);
          }}
        />
      </div>
      <div className="pair">
        <Choice
          label="Hãng xe"
          value={brand}
          hideLabel
          icon={<Tags />}
          onChange={(value) => {
            setPage({ filter: "", offset: 0 });
            setBrand(value);
            setYear("");
          }}
          items={[
            { label: "Tất cả hãng", value: "" },
            ...(data?.brands ?? []).map((label) => ({ label, value: label })),
          ]}
        />
        <YearFilter
          value={year}
          years={data?.years ?? []}
          onChange={(s) => {
            setPage({ filter: "", offset: 0 });
            setYear(s);
          }}
        />
      </div>
      {data?.fallback && (
        <p className="note">Mất kết nối. Chỉ hiển thị danh mục cơ bản.</p>
      )}
      <div className="catalogue" key={filter} aria-busy={loading}>
        {matching.length > 0 && matching[0].kind !== type && (
          <p className="note py-2">
            Kết quả trong {type === "car" ? "Xe máy" : "Ô tô"}
          </p>
        )}
        {loading && <p className="note py-4">Đang tìm xe…</p>}
        {matching.map((v) => (
          <button
            type="button"
            key={v.id}
            className="vehicle-row"
            aria-pressed={v.id === selected}
            onClick={() => select(v)}
          >
            <span className="vehicle-info">
              <b>{[v.brand, v.model, v.version].filter(Boolean).join(" ")}</b>
              <small>
                {[vehicleYear(v), v.fuel, v.cc && fmt(v.cc) + " cc"]
                  .filter(Boolean)
                  .join(" · ")}
              </small>
            </span>
            <span className="vehicle-consumption">
              {v.id === selected && <Check size={16} aria-label="Đang chọn" />}
              {v.combined ? (
                <span>
                  {fmt(v.combined, 3)} <small>L/100 km</small>
                </span>
              ) : (
                <small>Đo / nhập</small>
              )}
            </span>
          </button>
        ))}
        {!loading && data.total > matching.length && (
          <Button
            variant="outline"
            className="w-full"
            onClick={() => setPage({ filter, offset: matching.length })}
          >
            Xem thêm ({data.total - matching.length})
          </Button>
        )}
        {!loading && !matching.length && (
          <p className="note py-4">
            Chưa có xe phù hợp. Bạn có thể nhập thông số bên dưới.
          </p>
        )}
      </div>
      <p className="note">
        Chạm để chọn xe. Với xe thiếu thông số, bạn có thể đo qua lần đổ đầy
        bình hoặc nhập L/100 km.
      </p>
      <Button
        variant="outline"
        onClick={() => manual(type === "bike" ? "bike" : "car")}
      >
        <Plus /> Nhập xe thủ công
      </Button>
    </div>
  );
}
export function Sharing({ text }: { text: string }) {
  const [status, setStatus] = useState("");
  async function share(copy: boolean) {
    try {
      if (!copy && navigator.share) {
        await navigator.share({ title: "PetroCal", text });
        return;
      }
      await navigator.clipboard.writeText(text);
      setStatus("Đã sao chép");
    } catch (e) {
      if ((e as Error).name !== "AbortError")
        setStatus("Hãy chọn và sao chép nội dung phía trên.");
    }
  }
  return (
    <div className="stack">
      <div className="sharetext">{text}</div>
      <div className="pair">
        <Button variant="outline" onClick={() => share(true)}>
          <Copy /> Sao chép
        </Button>
        <Button onClick={() => share(false)}>
          <Share2 /> Chia sẻ
        </Button>
      </div>
      {status && (
        <p role="status" className="link">
          {status}
        </p>
      )}
    </div>
  );
}
export function Divide({ total, summary }: { total: number; summary: string }) {
  const [count, setCount] = useState(2),
    [driver, setDriver] = useState(true),
    [names, setNames] = useState<string[]>([]);
  const amounts = split(total, count, driver);
  const name = (i: number) => (i ? "Người " + (i + 1) : "Người lái");
  return (
    <div className="stack">
      <div className="between">
        <b>Số người kể cả lái xe</b>
        <div className="flex items-center gap-4">
          <Button
            disabled={count === 2}
            variant="outline"
            size="icon"
            aria-label="Giảm"
            onClick={() => setCount(count - 1)}
          >
            <Minus />
          </Button>
          {count}
          <Button
            variant="outline"
            size="icon"
            aria-label="Tăng"
            disabled={count === 60}
            onClick={() => setCount(count + 1)}
          >
            <Plus />
          </Button>
        </div>
      </div>
      <label className="toggle">
        <input
          type="checkbox"
          checked={driver}
          onChange={(e) => setDriver(e.target.checked)}
        />
        Người lái tham gia chia tiền
      </label>
      {amounts.map((a, i) => (
        <div key={i} className="between">
          <input
            className="standalone max-w-[60%]"
            maxLength={40}
            aria-label={name(i)}
            placeholder={name(i)}
            value={names[i] ?? ""}
            onChange={(e) => {
              const n = [...names];
              n[i] = e.target.value;
              setNames(n);
            }}
          />
          <b>{money(a)}</b>
        </div>
      ))}
      <Sharing
        text={
          summary +
          "\n" +
          amounts
            .map((a, i) => (names[i]?.trim() || name(i)) + ": " + money(a))
            .join("\n")
        }
      />
    </div>
  );
}
