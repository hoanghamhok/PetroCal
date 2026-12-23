"use client";

import { useId, useState } from "react";
import { CalendarDays, Check, ChevronDown } from "lucide-react";

export function YearFilter({
  years,
  value,
  onChange,
}: {
  years: string[];
  value: string;
  onChange: (year: string) => void;
}) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [editing, setEditing] = useState(false);
  const options = ["", ...years.filter((y) => !editing || y.startsWith(value))];

  function show() {
    setActive(-1);
    setEditing(false);
    setOpen(true);
  }
  function choose(year: string) {
    onChange(year);
    setOpen(false);
    setActive(-1);
  }
  return (
    <div
      className="year-filter"
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false);
      }}
      onKeyDown={(e) => {
        if (e.key === "Escape" && open) {
          e.preventDefault();
          e.stopPropagation();
          setOpen(false);
        }
      }}
    >
      <div className="control">
        <CalendarDays aria-hidden />
        <input
          role="combobox"
          aria-label="Đời xe"
          aria-expanded={open}
          aria-controls={id}
          aria-autocomplete="list"
          aria-activedescendant={
            open && active >= 0 ? id + "-" + active : undefined
          }
          autoComplete="off"
          inputMode="numeric"
          enterKeyHint="done"
          placeholder="Đời xe"
          maxLength={4}
          value={value}
          onFocus={(e) => {
            e.target.select();
            show();
          }}
          onClick={() => {
            if (!open) show();
          }}
          onChange={(e) => {
            const digits = e.target.value.replace(/\D/g, "").slice(0, 4);
            onChange(digits);
            setEditing(true);
            setOpen(digits.length < 4);
            setActive(-1);
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              if (open && active >= 0) choose(options[active]);
              else if (open && editing && value && options.length === 2)
                choose(options[1]);
              e.currentTarget.blur();
            } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
              e.preventDefault();
              if (!open) show();
              const next =
                active < 0
                  ? e.key === "ArrowDown"
                    ? 0
                    : options.length - 1
                  : (active +
                      (e.key === "ArrowDown" ? 1 : -1) +
                      options.length) %
                    options.length;
              setActive(next);
              requestAnimationFrame(() =>
                document
                  .getElementById(id + "-" + next)
                  ?.scrollIntoView({ block: "nearest" }),
              );
            }
          }}
        />
        <button
          type="button"
          className="year-toggle"
          aria-label="Danh sách đời xe"
          aria-expanded={open}
          aria-controls={id}
          onClick={() => (open ? setOpen(false) : show())}
        >
          <ChevronDown aria-hidden />
        </button>
      </div>
      {open && (
        <div
          className="year-options"
          role="listbox"
          aria-label="Chọn năm"
          id={id}
        >
          {options.map((y, i) => (
            <button
              type="button"
              role="option"
              tabIndex={-1}
              id={id + "-" + i}
              key={y}
              aria-selected={y === value}
              data-active={active === i}
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => {
                choose(y);
                if (document.activeElement instanceof HTMLElement)
                  document.activeElement.blur();
              }}
            >
              {y || "Tất cả đời xe"} {y === value && <Check size={16} />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
