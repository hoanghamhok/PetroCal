"use client";
import { useState } from "react";
import type { Vehicle } from "@prisma/client";
import { Droplets, Gauge } from "lucide-react";
import { fmt, normalize, title } from "@/lib/calc";
import { benchmark, hybrid } from "@/lib/engine";
import models from "@/models/engine.json";
import { loadHistory, logKey, measuredRate, type FillUp } from "@/lib/fill-ups";
import { Button } from "./ui/button";

type Props = {
  vehicle: Vehicle;
  selectedCc?: number;
  apply: (
    rate: number | null,
    source: "measured" | "reference",
    cc?: number,
  ) => void;
  usingMeasured: boolean;
};

function EngineReference({ vehicle, selectedCc, apply }: Props) {
  const bike = vehicle.kind === "bike";
  const model = bike ? models.bike : models.car;
  const [input, setInput] = useState(String(selectedCc ?? vehicle.cc ?? ""));
  const cc = Number(input.replace(",", "."));
  const result = benchmark(model, cc, normalize(vehicle.brand));
  return (
    <div className="stack">
      <p className="note">
        Dành cho xe xăng thông thường. Không dùng cho xe hybrid, xe hai thì hoặc
        xe đã thay đổi động cơ.
      </p>
      <label>
        Dung tích động cơ (cc)
        <input
          className="standalone"
          inputMode="decimal"
          placeholder={bike ? "Ví dụ 110" : "Ví dụ 1.500 cc, nhập 1500"}
          value={input}
          onChange={(e) => {
            if (/^\d{0,5}([,.]\d{0,2})?$/.test(e.target.value))
              setInput(e.target.value);
          }}
        />
      </label>
      {result && model ? (
        <>
          <div className="rate-summary" role="status">
            Mức tham khảo theo dung tích
            <b>{fmt(result.rate)} L/100 km</b>
            <span>
              Khoảng tham khảo {fmt(result.low)} – {fmt(result.high)} L/100 km
            </span>
          </div>
          <p className="note">
            {result.support} nhóm xe trong phạm vi ±20% dung tích. Ước tính từ
            mức công bố, chưa tính hao mòn.{" "}
            {model.useBrand &&
              result.effect !== 0 &&
              "Có hiệu chỉnh theo dữ liệu hãng " + vehicle.brand + "."}
          </p>
          {(bike || (vehicle.year && vehicle.year < 2006)) && (
            <p className="warning">
              {bike
                ? "Chưa đủ dữ liệu kiểm chứng cho xe máy trước 2019."
                : "Rất ít mẫu kiểm chứng cho ô tô trước 2006."}{" "}
              Xe cũ nên ưu tiên đo thực tế.
            </p>
          )}
          <Button
            onClick={() =>
              apply(Number(result.rate.toFixed(2)), "reference", cc)
            }
          >
            Dùng mức tham khảo
          </Button>
          <details>
            <summary>Độ chính xác khi kiểm thử</summary>
            <p className="note">
              Sai số tuyệt đối trung bình {fmt(model.mae)} L/100 km trên{" "}
              {model.testedFamilies} nhóm dòng xe được tách khỏi tập học. Khoảng
              trên dùng phân vị 80% của sai số log tuyệt đối trong kiểm thử
              chéo. Đây không phải cam kết về mức tiêu hao thực tế.
            </p>
          </details>
        </>
      ) : (
        input && (
          <p className="note" role="status">
            Chưa đủ mẫu gần dung tích này. Kiểm tra đơn vị cc hoặc chọn Đo thực
            tế.
          </p>
        )
      )}
    </div>
  );
}

function Measurements({ vehicle, apply, usingMeasured }: Props) {
  const [stored] = useState(() => {
    try {
      return loadHistory(vehicle.id);
    } catch {
      return null;
    }
  });
  const [entries, setEntries] = useState<FillUp[]>(stored ?? []);
  const [from, setFrom] = useState(String(entries.at(-1)?.to ?? ""));
  const [to, setTo] = useState("");
  const [amount, setAmount] = useState("");
  const [error, setError] = useState("");
  const draft = Boolean(to || amount);
  const next = draft
    ? [
        ...entries,
        {
          from: Number(from.replace(",", ".")),
          to: Number(to.replace(",", ".")),
          liters: Number(amount.replace(",", ".")),
        },
      ]
    : entries;
  const result = draft && (!from || !to || !amount) ? null : measuredRate(next);
  const fields = [
    { label: "ODO đầu (km)", input: from, set: setFrom },
    { label: "ODO cuối (km)", input: to, set: setTo },
    { label: "Đã đổ (lít)", input: amount, set: setAmount },
  ];
  function save(list: FillUp[]) {
    if (!stored) return;
    try {
      if (list.length)
        localStorage.setItem(logKey(vehicle.id), JSON.stringify(list));
      else localStorage.removeItem(logKey(vehicle.id));
    } catch {
      setError(
        "Không thể lưu trên trình duyệt. Kiểm tra dung lượng và quyền lưu dữ liệu.",
      );
      return;
    }
    apply(measuredRate(list)?.rate ?? null, "measured");
  }
  return (
    <div className="stack">
      <p className="note">
        Nhập số km trên đồng hồ (ODO) ở hai lần đổ đầy bình. Cộng số lít đổ sau
        mốc đầu đến hết lần thứ hai, kể cả các lần đổ lẻ.
      </p>
      {stored === null ? (
        <p className="warning">
          Không đọc được lịch sử. Dữ liệu cũ vẫn được giữ nguyên.
        </p>
      ) : (
        <>
          <div className="fill-fields">
            {fields.map(({ label, input, set }) => (
              <label key={label}>
                {label}
                <input
                  className="standalone"
                  inputMode="decimal"
                  value={input}
                  placeholder="0"
                  onChange={(e) => {
                    if (/^\d{0,7}([,.]\d{0,3})?$/.test(e.target.value))
                      set(e.target.value);
                  }}
                />
              </label>
            ))}
          </div>
          {result ? (
            <div className="rate-summary" role="status">
              {next.length} lần đo · {fmt(result.liters, 3)} lít /{" "}
              {fmt(result.km, 3)} km
              <b>{fmt(result.rate, 3)} L/100 km</b>
              <span>
                Dùng trực tiếp cho chuyến tương tự. Không nhân thêm hệ số.
              </span>
            </div>
          ) : draft && to && amount ? (
            <p role="alert" className="warning">
              Kiểm tra số km và lít. Mốc cuối phải lớn hơn mốc đầu, không trùng
              quãng đã lưu và mức tiêu hao phải từ trên 0 đến 100 L/100 km.
            </p>
          ) : null}
          {error && (
            <p role="alert" className="warning">
              {error}
            </p>
          )}
          <Button disabled={!result} onClick={() => save(next)}>
            {draft || !entries.length
              ? "Lưu và áp dụng"
              : "Dùng trung bình đã lưu"}
          </Button>
          {entries.length > 0 && (
            <details>
              <summary>Lịch sử đã lưu ({entries.length})</summary>
              <div className="fill-log">
                {entries
                  .map((e, i) => (
                    <div key={i} className="between">
                      <span>
                        {fmt(e.from)} → {fmt(e.to)} km
                      </span>
                      <b>{fmt(e.liters, 3)} L</b>
                    </div>
                  ))
                  .reverse()}
              </div>
              <button
                className="link"
                onClick={() => {
                  const list = entries.slice(0, -1);
                  if (!window.confirm("Xóa lần đo cuối khỏi lịch sử xe này?"))
                    return;
                  if (usingMeasured) save(list);
                  else {
                    try {
                      localStorage.setItem(
                        logKey(vehicle.id),
                        JSON.stringify(list),
                      );
                    } catch {
                      setError("Không thể cập nhật lịch sử.");
                      return;
                    }
                    setEntries(list);
                    setFrom(String(list.at(-1)?.to ?? ""));
                    setTo("");
                    setAmount("");
                  }
                }}
              >
                Xóa lần đo cuối
              </button>
            </details>
          )}
          <p className="note">
            Chỉ lưu trên trình duyệt này theo phiên bản xe. Dùng một lịch sử cho
            một chiếc xe. Ghi nhiều lần để giảm sai lệch khi đổ đầy.
          </p>
        </>
      )}
    </div>
  );
}

export function RateTools(props: Props) {
  const v = props.vehicle;
  const canEstimate = v.combined === null && v.fuel === "Xăng" && !hybrid(v);
  const [estimate, setEstimate] = useState(false);
  return (
    <div className="stack">
      <b>{title(v)}</b>
      {canEstimate && (
        <div className="segmented">
          <button aria-pressed={!estimate} onClick={() => setEstimate(false)}>
            <Droplets size={16} />
            Đo thực tế
          </button>
          <button aria-pressed={estimate} onClick={() => setEstimate(true)}>
            <Gauge size={16} />
            Theo dung tích
          </button>
        </div>
      )}
      {canEstimate && estimate ? (
        <EngineReference {...props} />
      ) : (
        <Measurements {...props} />
      )}
      {!canEstimate && !v.combined && (
        <p className="note">
          Chưa đủ dữ liệu để ước lượng theo dung tích cho động cơ này.
        </p>
      )}
    </div>
  );
}
