"use client";
import { useEffect, useState } from "react";
import Image from "next/image";
import dynamic from "next/dynamic";
import { useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import type { Vehicle } from "@prisma/client";
import {
  ArrowRight,
  ArrowUp,
  ChevronUp,
  CarFront,
  Building2,
  Trees,
  Milestone,
  Mountain,
  Waypoints,
  Tractor,
  Wrench,
  Leaf,
  Zap,
  Activity,
  Check,
  ChevronDown,
  ChevronRight,
  CircleHelp,
  Coins,
  Droplets,
  Fuel,
  Gauge,
  Map as MapIcon,
  MapPin,
  Menu,
  Moon,
  Motorbike,
  Pencil,
  Repeat2,
  RotateCcw,
  Route,
  Share2,
  SlidersHorizontal,
  Sun,
  Users,
  Wallet,
  WalletCards,
  X,
} from "lucide-react";
import {
  baseRate,
  calculate,
  defaults,
  fmt,
  money,
  options,
  roads,
  title,
  traffic,
  type Options,
} from "@/lib/calc";
import { dateVN, type Board } from "@/lib/prices";
import trip from "@/public/trip.png";
import {
  Catalogue,
  Change,
  Divide,
  Modal,
  PriceList,
  Region,
  Sharing,
} from "./dialogs";
import { Assistant, type Turn } from "./assistant";
import { Choice } from "./ui/choice";
import { Button } from "./ui/button";
import { RateTools } from "./rate-tools";
import { referenceBand } from "@/lib/engine";
import models from "@/models/engine.json";
const MapPanel = dynamic(() => import("./map"), {
  ssr: false,
  loading: () => <p>Đang tải bản đồ…</p>,
});
const headings = {
  consumption: "Đo và ước lượng tiêu hao",
  vehicle: "Tra cứu xe",
  region: "Khu vực đổ xăng",
  prices: "Giá xăng dầu",
  map: "Bản đồ hành trình",
  assistant: "Hỏi trợ lý",
  split: "Chia tiền xăng",
  share: "Chia sẻ kết quả",
  help: "Cách tính chi phí",
};
type Panel = keyof typeof headings;
function Decimal({
  label,
  value,
  onChange,
}: {
  label: string;
  value: number | undefined;
  onChange: (n: number) => void;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const displayed = value
    ? String(Number(value.toFixed(3))).replace(".", ",")
    : "";
  return (
    <input
      inputMode="decimal"
      enterKeyHint="done"
      onKeyDown={(e) => {
        if (e.key === "Enter") e.currentTarget.blur();
      }}
      aria-label={label}
      placeholder="Nhập số"
      value={draft ?? displayed}
      onFocus={(e) => {
        e.currentTarget.select();
        setDraft(displayed);
      }}
      onBlur={() => setDraft(null)}
      onChange={(e) => {
        const s = e.target.value;
        if (/^\d{0,6}([,.]\d{0,3})?$/.test(s)) {
          setDraft(s);
          onChange(Number(s.replace(",", ".")) || 0);
        }
      }}
    />
  );
}
function Vnd({
  label,
  value,
  onChange,
}: {
  label: string;
  value: number | undefined;
  onChange: (n: number) => void;
}) {
  return (
    <input
      aria-label={label}
      placeholder="Nhập giá"
      inputMode="numeric"
      enterKeyHint="done"
      onFocus={(e) => e.currentTarget.select()}
      onKeyDown={(e) => {
        if (e.key === "Enter") e.currentTarget.blur();
      }}
      value={value ? fmt(value) : ""}
      onChange={(e) =>
        onChange(Number(e.target.value.replace(/\D/g, "").slice(0, 11)))
      }
    />
  );
}
export default function Home({
  vehicles,
  initial,
  maps,
  assistant,
}: {
  vehicles: Vehicle[];
  initial: Board;
  maps: boolean;
  assistant: boolean;
}) {
  const [board, setBoard] = useState(initial),
    [dark, setDark] = useState(false),
    [menu, setMenu] = useState(false),
    [active, setActive] = useState("home");
  const [atResult, setAtResult] = useState(false);
  const [picked, setPicked] = useState<Vehicle | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  useEffect(() => {
    const target = document.getElementById("result");
    if (!target) return;
    const observer = new IntersectionObserver(
      ([entry]) =>
        setAtResult(entry.isIntersecting || entry.boundingClientRect.top < 0),
      { threshold: 0, rootMargin: "0px 0px -40% 0px" },
    );
    observer.observe(target);
    return () => observer.disconnect();
  }, []);
  const [panel, setPanel] = useState<Panel | null>(null),
    [ready, setReady] = useState(false);
  const {
    control,
    setValue: set,
    reset,
    register,
  } = useForm<Options>({
    resolver: zodResolver(options),
    defaultValues: defaults,
  });
  const o = useWatch({ control }) as Options;
  useEffect(() => {
    const controller = new AbortController();
    const restore = window.setTimeout(() => {
      try {
        const saved = JSON.parse(localStorage.getItem("petrocal-v1") || "{}");
        const parsed = options.safeParse(saved.options);
        if (parsed.success) {
          reset(parsed.data);
          const id = parsed.data.id;
          if (id && !vehicles.some((v) => v.id === id)) {
            fetch("/api/vehicles?id=" + encodeURIComponent(id), {
              signal: controller.signal,
            })
              .then((r) => (r.ok ? r.json() : null))
              .then((row) => {
                if (row?.id === id) setPicked((old) => old ?? row);
              })
              .catch(() => {});
          }
        }
        setDark(saved.dark === true);
      } catch {}
      setReady(true);
    }, 0);
    async function update() {
      try {
        const r = await fetch("/api/prices", { cache: "no-store" });
        if (!r.ok) throw Error();
        const data: Board = await r.json();
        setBoard((old) =>
          data.rates.length ? data : { ...old, warning: data.warning },
        );
      } catch {
        setBoard((old) => ({
          ...old,
          warning: "Không kết nối được. Giá lưu gần nhất có thể đã cũ.",
        }));
      }
    }
    const timer = setInterval(update, 30 * 60 * 1000);
    return () => {
      controller.abort();
      clearTimeout(restore);
      clearInterval(timer);
    };
  }, [reset, vehicles]);
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    if (ready && options.safeParse(o).success)
      try {
        localStorage.setItem(
          "petrocal-v1",
          JSON.stringify({ dark, options: o }),
        );
      } catch {}
  }, [o, dark, ready]);
  function open(p: Panel) {
    setMenu(false);
    setPanel(p);
  }
  const close = () => setPanel(null);
  const bike = o.kind === "bike",
    v = picked?.id === o.id ? picked : vehicles.find((x) => x.id === o.id);
  const name = v ? title(v) : o.name || "Xe nhập tay";
  const fuelOptions = board.rates.filter(
    (x) => !v || x.name.startsWith("DO") === (v.fuel === "Diesel"),
  );
  const fuels = fuelOptions.map((r) => r.name);
  if (!fuels.includes(o.fuel)) fuels.unshift(o.fuel);
  if (!fuelOptions.length) {
    for (const s of ["Xăng", "Diesel"])
      if (s !== o.fuel && (!v || s === v.fuel)) fuels.push(s);
  }
  const selectedFuel = fuelOptions.find((x) => x.name === o.fuel);
  const listed = selectedFuel?.prices[o.zone];
  const price = o.price ?? listed,
    rate = o.rate ?? baseRate(v, o.road) ?? undefined;
  const result = calculate(o, v, listed);
  const measured = o.rate !== null && o.rateSource === "measured";
  const reference = o.rate !== null && o.rateSource === "reference";
  const rateInfo = measured
    ? "Mức đo thực tế, không nhân thêm hệ số"
    : reference
      ? "Tham khảo theo động cơ " + fmt(o.engineCc ?? 0) + " cc"
      : "";
  const band =
    reference && result
      ? referenceBand(
          o.reverse ? result.km : result.total,
          bike ? models.bike : models.car,
        )
      : null;
  const interval = band
    ? o.reverse
      ? fmt(band.low) + " – " + fmt(band.high) + " km"
      : money(band.low) + " – " + money(band.high)
    : "";
  const total = result
    ? o.reverse
      ? fmt(result.km) + " km"
      : money(result.total)
    : "—";
  const summary = result
    ? "PetroCal · " +
      name +
      "\n" +
      fmt(result.km) +
      " km · " +
      fmt(result.liters, 3) +
      " lít · " +
      money(result.total) +
      "\n" +
      o.fuel +
      " · " +
      money(price!) +
      "/lít" +
      (rateInfo ? "\n" + rateInfo : "") +
      (interval ? "\nKhoảng tham khảo " + interval : "")
    : "";
  function choose(kind: Options["kind"], vehicle?: Vehicle) {
    setPicked(vehicle ?? null);
    let savedRate = null;
    if (
      vehicle &&
      (vehicle.combined === null || vehicle.id.startsWith("ad-"))
    ) {
      try {
        const n = Number(localStorage.getItem("petrocal-rate-" + vehicle.id));
        if (n > 0 && n <= 100) savedRate = n;
      } catch {}
    }
    const diesel = vehicle?.fuel === "Diesel";
    const changeFuel = o.fuel.startsWith("DO") !== diesel;
    reset({
      ...o,
      id: vehicle?.id ?? "",
      kind,
      name: "",
      rate: savedRate,
      rateSource: "manual",
      engineCc: undefined,
      price: changeFuel ? null : o.price,
      fuel: changeFuel
        ? (board.rates.find((r) => r.name.startsWith("DO") === diesel)?.name ??
          (diesel ? "DO 0,05S-II" : defaults.fuel))
        : o.fuel,
      road: kind === "bike" && o.road === 4 ? 0 : o.road,
      ac: kind === "car" && o.ac,
      people: kind === o.kind ? o.people : 1,
      load: kind === o.kind ? o.load : 0,
    });
    close();
  }
  function zone(z: number) {
    set("zone", z);
    set("price", null);
  }
  function mode(reverse: boolean) {
    if (reverse && !(o.km > 0 && o.km <= 100000)) set("km", defaults.km);
    if (!reverse && !(o.budget > 0 && o.budget <= 1e10))
      set("budget", defaults.budget);
    set("reverse", reverse);
  }
  function goto(id: string) {
    setActive(id);
    setMenu(false);
    document.getElementById(id)?.scrollIntoView({
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "instant"
        : "smooth",
    });
  }
  const nav = (
    <>
      {[
        "Trang chủ",
        "Tính tiền xăng",
        "Tra cứu xe",
        "Giá xăng dầu",
        "Bản đồ",
        ...(assistant ? ["Hỏi trợ lý"] : []),
      ].map((n, i) => (
        <button
          key={n}
          className={
            (i === 0 && active === "home") ||
            (i === 1 && active === "calculator")
              ? "active"
              : ""
          }
          onClick={() =>
            i < 2
              ? goto(i ? "calculator" : "home")
              : open(
                  (["vehicle", "prices", "map", "assistant"] as const)[i - 2],
                )
          }
        >
          {n}
        </button>
      ))}
    </>
  );
  return (
    <div id="home" inert={!ready} aria-busy={!ready}>
      <header>
        <div className="wrap navbar">
          <button className="brand" onClick={() => goto("home")}>
            <span>
              <Fuel size={24} strokeWidth={2.35} />
            </span>
            Petro<em>Cal</em>
          </button>
          <nav>{nav}</nav>
          <div className="flex items-center gap-2">
            <button
              aria-label={dark ? "Chế độ sáng" : "Chế độ tối"}
              className="theme"
              onClick={() => setDark(!dark)}
            >
              {dark ? <Sun /> : <Moon />}
            </button>
            <button
              className="mobileMenu"
              aria-label="Menu"
              aria-expanded={menu}
              onClick={() => setMenu(!menu)}
            >
              {menu ? <X /> : <Menu />}
            </button>
          </div>
        </div>
        {menu && (
          <>
            <button
              className="menuShade"
              aria-label="Đóng menu"
              onClick={() => setMenu(false)}
            />
            <nav className="drawer">{nav}</nav>
          </>
        )}
      </header>
      <main className="wrap">
        <section className="between intro">
          <div>
            <Image
              className="mobileArt"
              src={trip}
              alt=""
              sizes="(max-width: 610px) 68vw, 1px"
            />
            <h1>
              Đi bao xa, <em>biết bao tiền.</em>
            </h1>
            <p>Ước tính chi phí nhiên liệu cho hành trình của bạn.</p>
          </div>
          <button className="location" onClick={() => open("region")}>
            <MapPin size={18} />
            {o.province === "TP. Hồ Chí Minh" ? (
              <>
                <span className="fullCity">{o.province}</span>
                <span className="shortCity">TP.HCM</span>
              </>
            ) : (
              <span>{o.province}</span>
            )}
            <ChevronDown size={16} />
          </button>
        </section>
        <button
          className="card ticker"
          aria-label="Xem bảng giá xăng dầu"
          onClick={() => open("prices")}
        >
          <div className="mobilePrice">
            <Fuel size={17} />
            <span>{selectedFuel ? o.fuel : "Giá xăng dầu"}</span>
            {selectedFuel && (
              <>
                <b>{money(selectedFuel.prices[o.zone])}</b>
                <Change n={selectedFuel.changes[o.zone]} />
              </>
            )}
            <span className="mobilePriceLink">
              Bảng giá <ChevronRight size={15} />
            </span>
          </div>
          <div className="priceTitle">
            <span className="iconbox">
              <Fuel size={22} />
            </span>
            <div>
              <b>Giá xăng dầu</b>
              <small>
                Vùng {o.zone + 1} {board.day && "· " + dateVN(board.day)}
              </small>
            </div>
          </div>
          {board.rates.slice(0, 3).map((r) => (
            <div key={r.name} className="quote">
              <small>{r.name}</small>
              <div>
                <b>{money(r.prices[o.zone])}</b>
                <Change n={r.changes[o.zone]} />
              </div>
            </div>
          ))}
          <span className="more">
            Xem tất cả <ChevronRight size={17} />
          </span>
        </button>
        {board.warning && (
          <p role="alert" className="warning">
            {board.warning}
          </p>
        )}
        <div id="calculator" className="columns">
          <section className="card form">
            <div className="segmented modes">
              {[false, true].map((x) => (
                <button
                  key={String(x)}
                  aria-pressed={o.reverse === x}
                  onClick={() => mode(x)}
                >
                  {x ? <Wallet size={19} /> : <Route size={19} />}{" "}
                  {x ? "Tiền xăng" : "Km"} <ArrowRight size={16} />{" "}
                  {x ? "Km" : "Tiền xăng"}
                </button>
              ))}
            </div>
            <div className="between">
              <h2>Phương tiện</h2>
              <button
                className="link"
                onClick={() => {
                  try {
                    for (const key of Object.keys(localStorage))
                      if (key.startsWith("petrocal-rate-"))
                        localStorage.removeItem(key);
                  } catch {}
                  setPicked(null);
                  reset(defaults);
                }}
              >
                <RotateCcw size={15} />
                Đặt lại
              </button>
            </div>
            <div className="pair vehicle">
              {["Xe máy", "Ô tô"].map((t, i) => (
                <button
                  key={t}
                  aria-pressed={bike === (i === 0)}
                  onClick={() => {
                    if (bike !== (i === 0))
                      choose(
                        i ? "car" : "bike",
                        vehicles.find(
                          (x) =>
                            x.id === (i ? "toyota-vios-1-5e-cvt" : defaults.id),
                        ),
                      );
                  }}
                >
                  {i ? <CarFront /> : <Motorbike />}
                  {t}
                  <i>
                    {bike === (i === 0) && <Check size={12} strokeWidth={3} />}
                  </i>
                </button>
              ))}
            </div>
            <div className="pair fields modelFields">
              <div>
                <div className="label">Dòng xe</div>
                <button
                  className="control choice-trigger"
                  aria-haspopup="dialog"
                  aria-label="Dòng xe"
                  title={name}
                  onClick={() => open("vehicle")}
                >
                  {bike ? <Motorbike /> : <CarFront />}
                  <span className="choice-text truncate">
                    {v ? name : "Nhập thủ công"}
                  </span>
                  <ChevronDown className="choice-chevron" />
                </button>
              </div>
              <div>
                <div className="label">
                  Mức tiêu hao{" "}
                  {v && o.rate !== null && (
                    <button
                      className="link"
                      onClick={() => {
                        set("rate", null);
                        set("rateSource", "manual");
                        set("engineCc", undefined);
                        try {
                          localStorage.removeItem("petrocal-rate-" + v.id);
                        } catch {}
                      }}
                    >
                      {v.combined ? "Mặc định" : "Xóa"}
                    </button>
                  )}
                </div>
                <div className="control">
                  <Decimal
                    label="Mức tiêu hao"
                    value={rate}
                    onChange={(n) => {
                      set("rate", n);
                      set("rateSource", "manual");
                      set("engineCc", undefined);
                      if (
                        v &&
                        (v.combined === null || v.id.startsWith("ad-"))
                      ) {
                        try {
                          const key = "petrocal-rate-" + v.id;
                          if (n > 0 && n <= 100)
                            localStorage.setItem(key, String(n));
                          else localStorage.removeItem(key);
                        } catch {}
                      }
                    }}
                  />
                  <span>L/100 km</span>
                  <Pencil />
                </div>
              </div>
            </div>
            {v && (
              <div className="rate-tools">
                {v.id.startsWith("press-") && o.rate === null && (
                  <p className="note">
                    Mức hãng công bố khi giới thiệu xe. Nguồn chưa nêu rõ chu
                    trình thử.
                  </p>
                )}
                <button
                  type="button"
                  className="link"
                  onClick={() => open("consumption")}
                >
                  <Gauge size={16} />
                  {v.combined
                    ? "Đo tiêu hao thực tế"
                    : "Đo hoặc ước lượng tiêu hao"}
                  <ChevronRight size={15} />
                </button>
                {rateInfo ? (
                  <p className="note" role="status">
                    {rateInfo}.{" "}
                    {reference ? "Mức này chưa tính độ mòn của xe." : ""}
                  </p>
                ) : !v.combined && !rate ? (
                  <p className="note" role="status">
                    Chưa có thông số. Nhập L/100 km hoặc dùng công cụ đo.
                  </p>
                ) : null}
              </div>
            )}
            {o.rate !== null && !rateInfo && (
              <p className="note">
                Mức nhập tay đã bao gồm tình trạng xe. Các hệ số chuyến đi khác
                vẫn áp dụng.
              </p>
            )}
            {!v && (
              <label>
                Tên xe và phiên bản
                <input
                  className="standalone"
                  placeholder="Ví dụ: Xe máy 110 cc"
                  maxLength={90}
                  {...register("name")}
                />
              </label>
            )}
            <div className="pair fields">
              <Choice
                label="Loại nhiên liệu"
                value={o.fuel}
                icon={<Fuel />}
                items={fuels.map((label) => {
                  const amount = fuelOptions.find((r) => r.name === label)
                    ?.prices[o.zone];
                  return {
                    value: label,
                    label,
                    detail: amount ? money(amount) + "/L" : "Tự nhập",
                  };
                })}
                onChange={(value) => {
                  set("fuel", value);
                  set("price", null);
                }}
              />
              <div>
                <div className="label">
                  Giá nhiên liệu{" "}
                  {o.price !== null && (
                    <button className="link" onClick={() => set("price", null)}>
                      Khôi phục
                    </button>
                  )}
                </div>
                <div className="control">
                  <Vnd
                    label="Giá nhiên liệu"
                    value={price}
                    onChange={(n) => set("price", n)}
                  />
                  <span>₫/lít</span>
                  <Pencil />
                </div>
              </div>
            </div>
            <hr />
            <div className="journey">
              <div className="between">
                <h2>Hành trình</h2>
                <button className="link" onClick={() => open("map")}>
                  <MapIcon size={17} />
                  Chọn trên bản đồ
                </button>
              </div>
              {o.reverse ? (
                <div>
                  <div className="label">Ngân sách</div>
                  <div className="control">
                    <Wallet />
                    <Vnd
                      label="Ngân sách"
                      value={o.budget}
                      onChange={(n) => set("budget", n)}
                    />
                    <span>₫</span>
                  </div>
                </div>
              ) : (
                <div className="pair distanceFields">
                  <div>
                    <div className="label">
                      <span className="longLabel">Quãng đường một chiều</span>
                      <span className="shortLabel">Quãng đường</span>
                    </div>
                    <div className="control">
                      <Route />
                      <Decimal
                        label="Quãng đường"
                        value={o.km}
                        onChange={(n) => set("km", n)}
                      />
                      <span>km</span>
                    </div>
                  </div>
                  <div>
                    <div className="label">Loại chuyến đi</div>
                    <div className="segmented way">
                      <button
                        aria-pressed={!o.round}
                        onClick={() => set("round", false)}
                      >
                        Một chiều
                      </button>
                      <button
                        aria-pressed={o.round}
                        onClick={() => set("round", true)}
                      >
                        Khứ hồi
                      </button>
                    </div>
                  </div>
                </div>
              )}
              <div
                className="presets"
                role="group"
                aria-label={o.reverse ? "Ngân sách nhanh" : "Quãng đường nhanh"}
              >
                {(o.reverse
                  ? [20000, 50000, 100000, 200000]
                  : [5, 10, 20, 50, 100]
                ).map((n) => (
                  <button
                    key={n}
                    aria-pressed={n === (o.reverse ? o.budget : o.km)}
                    onClick={() => set(o.reverse ? "budget" : "km", n)}
                  >
                    {o.reverse ? money(n) : n + " km"}
                  </button>
                ))}
              </div>
            </div>
            <div className="pair fields">
              <Choice
                label="Giao thông"
                value={o.traffic}
                onChange={(value) => {
                  set("traffic", value);
                  set("peak", false);
                }}
                items={traffic.map((label, value) => ({
                  label,
                  value,
                  icon: (
                    <i
                      aria-hidden="true"
                      className={"traffic-dot level-" + value}
                    />
                  ),
                }))}
              />
              <Choice
                label="Loại đường"
                value={o.road}
                onChange={(value) => set("road", value)}
                items={roads
                  .map((label, value) => ({
                    label,
                    value,
                    icon: [
                      <Waypoints key="mix" />,
                      <Building2 key="city" />,
                      <Trees key="suburb" />,
                      <Milestone key="road" />,
                      <Route key="highway" />,
                      <Tractor key="rural" />,
                      <Mountain key="hill" />,
                    ][value],
                  }))
                  .filter((item) => !bike || item.value !== 4)}
              />
            </div>
            <details className="advanced">
              <summary className="between">
                <span className="link">
                  <SlidersHorizontal size={18} />
                  Tùy chọn nâng cao
                </span>
                <ChevronDown size={18} />
              </summary>
              <div className="pair fields">
                <label className="toggle">
                  <input
                    type="checkbox"
                    checked={o.peak}
                    onChange={(e) => {
                      set("peak", e.target.checked);
                      set("traffic", e.target.checked ? 2 : 1);
                    }}
                  />
                  Giờ cao điểm
                </label>
                {!bike && (
                  <label className="toggle">
                    <input type="checkbox" {...register("ac")} />
                    Điều hòa
                  </label>
                )}
              </div>
              <div className="pair fields">
                <label>
                  Số người trên xe
                  <input
                    className="standalone"
                    type="number"
                    min={1}
                    max={60}
                    {...register("people", { valueAsNumber: true })}
                  />
                </label>
                <label>
                  Hành lý (kg)
                  <input
                    className="standalone"
                    type="number"
                    min={0}
                    max={10000}
                    {...register("load", { valueAsNumber: true })}
                  />
                </label>
                <Choice
                  label="Tình trạng xe"
                  value={o.condition}
                  onChange={(value) => set("condition", value)}
                  items={["Tốt", "Trung bình", "Kém"].map((label, value) => ({
                    label,
                    value,
                  }))}
                  icon={<Wrench />}
                />
                <Choice
                  label="Phong cách lái"
                  value={o.style}
                  onChange={(value) => set("style", value)}
                  items={["Bình thường", "Tiết kiệm", "Tăng tốc nhiều"].map(
                    (label, value) => ({
                      label,
                      value,
                      icon: [
                        <Activity key="normal" />,
                        <Leaf key="eco" />,
                        <Zap key="high" />,
                      ][value],
                    }),
                  )}
                />
              </div>
              <p className="note">
                {measured
                  ? "Bạn đang dùng mức đo thực tế. Các tùy chọn trên không thay đổi mức tiêu hao."
                  : "Giờ cao điểm gợi ý mức đông xe. Các hệ số là giả định ước tính, có thể khác thực tế."}
              </p>
            </details>
          </section>
          <aside>
            <section className="card result" id="result">
              <Image
                src={trip}
                alt="Xe máy xanh và ô tô trên đường ven thành phố"
                priority
                sizes="(max-width: 860px) 100vw, 480px"
              />
              <div className="resultBody">
                <div className="between">
                  <h2>
                    {o.reverse ? "Quãng đường dự kiến" : "Chi phí dự kiến"}
                  </h2>
                  <button
                    className="help"
                    aria-label="Cách tính"
                    onClick={() => open("help")}
                  >
                    <CircleHelp size={19} />
                  </button>
                </div>
                <strong aria-live="polite">{total}</strong>
                {interval && (
                  <p className="rate-range">
                    Khoảng tham khảo <b>{interval}</b>
                  </p>
                )}
                {rateInfo && (
                  <p className="note">
                    {rateInfo}
                    {interval
                      ? ". Khoảng trên chỉ xét sai số mô hình theo dung tích."
                      : ""}
                  </p>
                )}
                {result ? (
                  <>
                    <div className="stats">
                      <div>
                        <Route />
                        Quãng đường<b>{fmt(result.km)} km</b>
                      </div>
                      <div>
                        <Droplets />
                        Nhiên liệu<b>{fmt(result.liters, 3)} lít</b>
                      </div>
                      <div>
                        <Coins />
                        Chi phí/km<b>{money(result.unit)}</b>
                      </div>
                    </div>
                    <div className="rows">
                      {o.reverse ? (
                        <>
                          <div>
                            <Repeat2 />
                            Một chiều nếu quay về<b>{fmt(result.km / 2)} km</b>
                          </div>
                          {result.scenarios.map((km, i) => (
                            <div key={i}>
                              {traffic[i]}
                              <b>{fmt(km)} km</b>
                            </div>
                          ))}
                        </>
                      ) : (
                        <>
                          <div>
                            <ArrowRight />
                            Một chiều<b>{money(result.one)}</b>
                          </div>
                          <div>
                            <Repeat2 />
                            Khứ hồi<b>{money(result.one * 2)}</b>
                          </div>
                        </>
                      )}
                      <div>
                        <Gauge />
                        Tiêu hao ước tính<b>{fmt(result.rate, 3)} L/100 km</b>
                      </div>
                    </div>
                    <div className="actions">
                      <Button onClick={() => open("split")}>
                        <Users />
                        Chia tiền
                      </Button>
                      <Button variant="outline" onClick={() => open("share")}>
                        <Share2 />
                        Chia sẻ
                      </Button>
                    </div>
                  </>
                ) : (
                  <p className="warning">
                    Kiểm tra mức tiêu hao (0–100), giá nhiên liệu, quãng đường
                    hoặc ngân sách và các tùy chọn đã nhập. Giá trị cần lớn hơn
                    0.
                  </p>
                )}
              </div>
            </section>
            {!o.reverse && (
              <details className="card frequency">
                <summary className="between">
                  <span>
                    <WalletCards />
                    Chi phí định kỳ
                  </span>
                  <ChevronDown size={18} />
                </summary>
                <div className="rows">
                  {(["trips", "days", "month"] as const).map((k, i) => (
                    <div key={k}>
                      <label>
                        {["Chuyến/ngày", "Ngày/tuần", "Ngày/tháng"][i]}
                        <input
                          type="number"
                          min={1}
                          max={[100, 7, 31][i]}
                          {...register(k, { valueAsNumber: true })}
                        />
                      </label>
                      <b>
                        {result
                          ? money([result.daily, result.week, result.month][i])
                          : "—"}
                      </b>
                    </div>
                  ))}
                </div>
              </details>
            )}
            <p className="note text-center px-3 mt-4">
              Chi phí thực tế có thể thay đổi theo điều kiện di chuyển.
            </p>
          </aside>
        </div>
        <footer>PetroCal · Đi bao xa, biết bao tiền.</footer>
      </main>
      <button
        className="mobileTotal"
        onClick={() => goto(atResult ? "calculator" : "result")}
      >
        <span>
          {o.reverse ? "Quãng đường dự kiến" : "Chi phí dự kiến"}
          <b>{total}</b>
        </span>
        <span className="totalAction">
          {atResult ? (
            <>
              <ArrowUp size={17} />
              Chỉnh sửa
            </>
          ) : (
            <>
              Xem chi tiết
              <ChevronUp size={18} />
            </>
          )}
        </span>
      </button>
      {panel && (
        <Modal heading={headings[panel]} close={close} wide={panel === "map"}>
          {panel === "consumption" && v && (
            <RateTools
              vehicle={v}
              selectedCc={o.engineCc}
              usingMeasured={measured}
              apply={(rate, source, cc) => {
                set("rate", rate);
                set("rateSource", rate === null ? "manual" : source);
                set("engineCc", cc);
                try {
                  localStorage.removeItem("petrocal-rate-" + v.id);
                } catch {}
                close();
              }}
            />
          )}
          {panel === "prices" && (
            <PriceList board={board} zone={o.zone} choose={zone} />
          )}
          {panel === "region" && (
            <Region
              place={o.province}
              zone={o.zone}
              apply={(p, z) => {
                set("province", p);
                zone(z);
                close();
              }}
            />
          )}
          {panel === "vehicle" && (
            <Catalogue
              vehicles={vehicles}
              selected={o.id}
              kind={o.kind}
              select={(x) => choose(x.kind === "car" ? "car" : "bike", x)}
              manual={choose}
            />
          )}
          {panel === "share" && <Sharing text={summary} />}
          {panel === "split" && result && (
            <Divide total={result.total} summary={summary} />
          )}
          {panel === "assistant" && (
            <Assistant turns={turns} update={setTurns} />
          )}
          {panel === "map" && (
            <MapPanel
              enabled={maps}
              bike={bike}
              apply={(km, t) => {
                if (t !== null) {
                  set("traffic", t);
                  set("peak", false);
                }
                set("km", km);
                mode(false);
                close();
                goto("calculator");
              }}
            />
          )}
          {panel === "help" && (
            <div className="stack">
              <p>
                {name} · {roads[o.road]} · {traffic[o.traffic]}
              </p>
              {result && (
                <>
                  {measured ? (
                    <p>
                      Mức đo bằng tổng số lít đã đổ chia cho tổng quãng đường
                      rồi nhân 100. Không áp dụng thêm hệ số.
                    </p>
                  ) : (
                    <p>
                      Mức cơ sở {fmt(result.base, 3)} L/100 km. Hệ số ước tính
                      lần lượt cho giao thông, địa hình, tải, tình trạng xe,
                      cách lái và điều hòa.
                    </p>
                  )}
                  {reference && (
                    <p>
                      {rateInfo}. Dự đoán từ mức công bố của nhóm xe xăng, chưa
                      kiểm chứng với xe thực tế của bạn.
                    </p>
                  )}
                  <p className="sharetext">
                    {fmt(result.base, 3)} ×{" "}
                    {Object.values(result.factors)
                      .map((x) => fmt(x, 4))
                      .join(" × ")}{" "}
                    ≈ {fmt(result.rate, 3)} L/100 km
                  </p>
                  <p>
                    {o.reverse
                      ? "Quãng đường = ngân sách ÷ giá mỗi lít × 100 ÷ mức tiêu hao."
                      : "Chi phí = tổng km × mức tiêu hao ÷ 100 × giá mỗi lít."}
                  </p>
                </>
              )}
              <p className="note">
                Dùng định mức đô thị hoặc ngoài đô thị khi có, còn lại dùng mức
                kết hợp hoặc số tự nhập. Hệ số mô phỏng chưa được kiểm chứng
                trên từng xe. Khứ hồi giả định hai chiều giống nhau.
              </p>
              {v && (
                <div className="stack">
                  <p className="note">
                    {[
                      v.fuel,
                      v.cc && "Động cơ " + fmt(v.cc) + " cc",
                      v.tank && "Bình " + fmt(v.tank) + " L",
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                    <br />
                    {[
                      v.urban && "Nội đô " + fmt(v.urban, 3),
                      v.extra && "Ngoài đô thị " + fmt(v.extra, 3),
                      v.combined && "Kết hợp " + fmt(v.combined, 3),
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                    {v.combined ? " L/100 km" : "Chưa có thông số tiêu hao"}
                  </p>
                  <a
                    className="link"
                    target="_blank"
                    rel="noreferrer"
                    href={v.source}
                  >
                    {v.combined ? "Nguồn thông số xe" : "Nguồn tên và năm xe"}{" "}
                    <ChevronRight size={15} />
                  </a>
                </div>
              )}
            </div>
          )}
        </Modal>
      )}
    </div>
  );
}
