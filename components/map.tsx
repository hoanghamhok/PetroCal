"use client";
import { useState, useEffect, useRef, useId } from "react";
import L from "leaflet";
import { LocateFixed, MapPin, Route, Plus, X } from "lucide-react";
import { Choice } from "./ui/choice";
import { Button } from "./ui/button";
import { fmt, traffic } from "@/lib/calc";
import type { Point, Path } from "@/lib/map";
type Stop = { name: string; point?: Point };
type Suggestion = { ref_id: string; display: string };
async function request(body: object, signal?: AbortSignal) {
  const r = await fetch("/api/map", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (!r.ok) throw Error();
  return r.json();
}
function Location({
  stop,
  label,
  change,
  error,
}: {
  stop: Stop;
  label: string;
  change: (s: Stop) => void;
  error: () => void;
}) {
  const [items, set] = useState<Suggestion[]>([]);
  const [message, msg] = useState("");
  const [focused, setFocused] = useState(false);
  const [active, setActive] = useState(-1);
  const listId = useId();
  const visible = focused && !stop.point && items.length > 0;
  const selectedRequest = useRef<AbortController | null>(null);
  useEffect(() => () => selectedRequest.current?.abort(), [stop]);
  async function pick(x: Suggestion) {
    selectedRequest.current?.abort();
    const controller = new AbortController();
    selectedRequest.current = controller;
    set([]);
    try {
      const point = await request(
        { action: "place", refid: x.ref_id },
        controller.signal,
      );
      if (!controller.signal.aborted) change({ name: x.display, point });
    } catch {
      if (!controller.signal.aborted) error();
    }
  }
  useEffect(() => {
    if (stop.point || stop.name.trim().length < 3) return;
    const controller = new AbortController();
    const t = setTimeout(async () => {
      try {
        const data = await request(
          { action: "autocomplete", text: stop.name },
          controller.signal,
        );
        if (controller.signal.aborted) return;
        setActive(-1);
        set(data);
        msg(data.length ? "" : "Không có gợi ý phù hợp");
      } catch {
        if (!controller.signal.aborted)
          msg("Không lấy được địa chỉ. Thử chọn trên bản đồ.");
      }
    }, 400);
    return () => {
      clearTimeout(t);
      controller.abort();
    };
  }, [stop]);
  return (
    <div className="relative flex-1 min-w-0">
      <input
        className="standalone"
        maxLength={180}
        aria-label={label}
        role="combobox"
        aria-autocomplete="list"
        aria-controls={visible ? listId : undefined}
        aria-expanded={visible}
        aria-activedescendant={
          visible && active >= 0 ? listId + "-" + active : undefined
        }
        onFocus={() => setFocused(true)}
        onBlur={() => setFocused(false)}
        onKeyDown={(e) => {
          if (!visible) return;
          if (e.key === "Escape") {
            e.preventDefault();
            set([]);
          }
          if (e.key === "Enter" && items[active]) {
            e.preventDefault();
            void pick(items[active]);
          }
          if (e.key === "ArrowUp" || e.key === "ArrowDown") {
            e.preventDefault();
            const next =
              e.key === "ArrowDown"
                ? (active + 1) % items.length
                : active < 1
                  ? items.length - 1
                  : active - 1;
            setActive(next);
            document
              .getElementById(listId + "-" + next)
              ?.scrollIntoView({ block: "nearest" });
          }
        }}
        placeholder={label}
        value={stop.name}
        onChange={(e) => {
          change({ name: e.target.value });
          set([]);
          msg("");
        }}
      />
      {!stop.point && message && <p className="note">{message}</p>}
      {visible && (
        <div
          className="suggestions"
          id={listId}
          role="listbox"
          aria-label={label}
        >
          {items.map((x, i) => {
            const [name, ...address] = x.display.split(", ");
            return (
              <button
                key={x.ref_id}
                id={listId + "-" + i}
                role="option"
                aria-selected={active === i}
                tabIndex={-1}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => pick(x)}
              >
                <MapPin />
                <span>
                  {name}
                  {address.length > 0 && <small>{address.join(", ")}</small>}
                </span>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
export default function MapPanel({
  enabled,
  bike,
  apply,
}: {
  enabled: boolean;
  bike: boolean;
  apply: (n: number, t: number | null) => void;
}) {
  const host = useRef<HTMLDivElement>(null),
    map = useRef<L.Map | null>(null);
  const [manual, setManual] = useState("");
  const [stops, update] = useState<Stop[]>([{ name: "" }, { name: "" }]);
  const [routes, setRoutes] = useState<Path[]>([]),
    [selected, select] = useState(0),
    [busy, setBusy] = useState(false),
    [message, setMessage] = useState("");
  const route = routes[selected];
  const lookup = useRef<AbortController | null>(null);
  function clearRoute() {
    lookup.current?.abort();
    setBusy(false);
    select(0);
    setRoutes([]);
  }
  const failure = () =>
    setMessage(
      "Không tìm thấy lộ trình hoặc dịch vụ tạm gián đoạn. Hãy kiểm tra các điểm hoặc nhập km thủ công.",
    );
  useEffect(() => {
    const instance = L.map(host.current!).setView([16.05, 108.2], 5);
    map.current = instance;
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution:
        '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      maxZoom: 19,
    }).addTo(instance);
    instance.on("click", ({ latlng }) => {
      if (!enabled) return;
      update((old) => {
        const i = old.findIndex((s) => !s.point);
        return old.map((s, j) =>
          i !== j
            ? s
            : {
                name: latlng.lat.toFixed(5) + ", " + latlng.lng.toFixed(5),
                point: [latlng.lat, latlng.lng],
              },
        );
      });
    });
    return () => {
      lookup.current?.abort();
      instance.remove();
      map.current = null;
    };
  }, [enabled]);
  useEffect(() => {
    const m = map.current!;
    const layer = L.layerGroup().addTo(m);
    const pts: Point[] = [];
    stops.forEach(({ point }, i) => {
      if (point) {
        pts.push(point);
        L.circleMarker(point, { radius: 11, color: "#047857", fillOpacity: 1 })
          .bindTooltip(String(i + 1), {
            permanent: true,
            direction: "center",
            className: "pin",
          })
          .addTo(layer);
      }
    });
    if (route) {
      const l = L.polyline(route.coords, { color: "#059669", weight: 6 }).addTo(
        layer,
      );
      m.fitBounds(l.getBounds(), { padding: [24, 24] });
    } else if (pts.length)
      m.fitBounds(L.latLngBounds(pts), { maxZoom: 14, padding: [24, 24] });
    return () => {
      layer.remove();
    };
  }, [route, stops]);
  function change(i: number, s: Stop) {
    setMessage("");
    clearRoute();
    update((old) => old.map((v, j) => (i === j ? s : v)));
  }
  function gps() {
    if (!navigator.geolocation)
      return setMessage("Trình duyệt không hỗ trợ định vị.");
    navigator.geolocation.getCurrentPosition(
      ({ coords: c }) =>
        change(0, {
          name: "Vị trí hiện tại",
          point: [c.latitude, c.longitude],
        }),
      () => setMessage("Không lấy được vị trí. Hãy kiểm tra quyền định vị."),
      { timeout: 10000 },
    );
  }
  async function find() {
    clearRoute();
    setBusy(true);
    setMessage("");
    const controller = new AbortController();
    lookup.current = controller;
    try {
      setRoutes(
        await request(
          { action: "route", points: stops.map((s) => s.point), bike },
          controller.signal,
        ),
      );
    } catch {
      if (!controller.signal.aborted) failure();
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  return (
    <div className="stack">
      {enabled ? (
        <>
          <p className="note">
            Lộ trình {bike ? "xe máy" : "ô tô"} · Chọn gợi ý hoặc chạm bản đồ để
            thêm tọa độ. Địa chỉ và tọa độ được gửi tới VIETMAP khi tra cứu.
          </p>
          {stops.map((s, i) => (
            <div key={i} className="between">
              {i + 1}.
              <Location
                stop={s}
                label={
                  !i
                    ? "Điểm xuất phát"
                    : i === stops.length - 1
                      ? "Điểm đến"
                      : "Điểm dừng"
                }
                change={(v) => change(i, v)}
                error={failure}
              />
              {!i ? (
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={gps}
                  aria-label="Vị trí hiện tại"
                >
                  <LocateFixed />
                </Button>
              ) : i < stops.length - 1 ? (
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label="Xóa điểm dừng"
                  onClick={() => {
                    clearRoute();
                    update(stops.filter((_, k) => k !== i));
                  }}
                >
                  <X />
                </Button>
              ) : null}
            </div>
          ))}
          <div className="between">
            <Button
              variant="outline"
              size="sm"
              disabled={stops.length >= 8}
              onClick={() => {
                clearRoute();
                update([...stops.slice(0, -1), { name: "" }, stops.at(-1)!]);
              }}
            >
              <Plus />
              Điểm dừng
            </Button>
            <Button
              size="sm"
              disabled={busy || stops.some((s) => !s.point)}
              onClick={find}
            >
              {busy ? "Đang tìm…" : "Tìm đường"}
            </Button>
          </div>
        </>
      ) : (
        <>
          <p className="warning">
            Chưa cấu hình khóa VIETMAP để tìm địa chỉ và tính đường đi. Bạn có
            thể xem bản đồ và tự nhập khoảng cách.
          </p>
          <label>
            Quãng đường một chiều (km)
            <input
              className="standalone"
              placeholder="Ví dụ 12,5"
              inputMode="decimal"
              value={manual}
              onChange={(e) => {
                if (/^\d{0,6}([.,]\d{0,3})?$/.test(e.target.value))
                  setManual(e.target.value);
              }}
            />
          </label>
          <Button
            disabled={
              !(
                Number(manual.replace(",", ".")) > 0 &&
                Number(manual.replace(",", ".")) <= 100000
              )
            }
            onClick={() => apply(Number(manual.replace(",", ".")), null)}
          >
            Dùng số km đã nhập
          </Button>
        </>
      )}
      {message && <p className="warning">{message}</p>}
      {routes.length > 1 && (
        <Choice
          hideLabel
          label="Chọn tuyến"
          icon={<Route />}
          value={selected}
          onChange={select}
          items={routes.map((path, value) => ({
            value,
            label:
              "Tuyến " +
              (value + 1) +
              " · " +
              fmt(path.km, 3) +
              " km · " +
              path.minutes +
              " phút",
          }))}
        />
      )}
      <div ref={host} className="mapview" />
      {route && (
        <>
          <p>
            <b>
              {fmt(route.km, 3)} km · {route.minutes} phút
            </b>{" "}
            · VIETMAP{" "}
            {route.congestion !== null &&
              " · Gợi ý giao thông: " + traffic[route.congestion]}
          </p>
          <Button
            onClick={() => apply(Number(route.km.toFixed(3)), route.congestion)}
          >
            Dùng quãng đường này
          </Button>
        </>
      )}
    </div>
  );
}
