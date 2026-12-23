"use client";

import { useState, type ReactNode } from "react";
import * as Select from "@radix-ui/react-select";
import * as Popover from "@radix-ui/react-popover";
import { Command } from "cmdk";
import { Check, ChevronDown, Search } from "lucide-react";
import { normalize } from "@/lib/calc";

type Item<T> = {
  value: T;
  label: string;
  icon?: ReactNode;
  detail?: string;
};

type ChoiceProps<T> = {
  label: string;
  value: T;
  onChange: (value: T) => void;
  items: Item<T>[];
  icon?: ReactNode;
  hideLabel?: boolean;
};

function ChoiceText<T>({
  item,
  icon,
  showDetail,
}: {
  item: Item<T>;
  icon?: ReactNode;
  showDetail?: boolean;
}) {
  return (
    <>
      {item.icon ?? icon}
      <span className="choice-text">{item.label}</span>
      {showDetail && item.detail && <small>{item.detail}</small>}
    </>
  );
}

export function Choice<T extends string | number>({
  label,
  value,
  items,
  onChange,
  icon,
  hideLabel,
}: ChoiceProps<T>) {
  const current = items.find((item) => item.value === value);
  // Radix reserves the empty string for clearing a selection. Filters use it for "all".
  const key = (v: T) => "choice-" + v;
  return (
    <div className="choice">
      {!hideLabel && <div className="label">{label}</div>}
      <Select.Root
        value={key(value)}
        onValueChange={(id) => {
          const next = items.find((item) => key(item.value) === id);
          if (next) onChange(next.value);
        }}
      >
        <Select.Trigger
          className="choice-trigger"
          aria-label={label}
          title={current?.label}
        >
          {current && <ChoiceText item={current} icon={icon} />}
          <ChevronDown className="choice-chevron" />
        </Select.Trigger>
        <Select.Portal>
          <Select.Content
            className="choice-popup"
            position="popper"
            align="start"
            sideOffset={6}
            collisionPadding={12}
          >
            <Select.Viewport className="choice-list">
              {items.map((item) => (
                <Select.Item
                  className="choice-item"
                  key={item.value}
                  value={key(item.value)}
                  textValue={item.label}
                >
                  {item.icon ?? icon}
                  <span className="choice-text">
                    <Select.ItemText>{item.label}</Select.ItemText>
                  </span>
                  {item.detail && <small>{item.detail}</small>}
                  <Select.ItemIndicator className="choice-check">
                    <Check />
                  </Select.ItemIndicator>
                </Select.Item>
              ))}
            </Select.Viewport>
          </Select.Content>
        </Select.Portal>
      </Select.Root>
    </div>
  );
}

export function SearchChoice({
  label,
  items,
  value,
  onChange,
  icon,
}: ChoiceProps<string>) {
  const [open, setOpen] = useState(false);
  return (
    <div className="choice">
      <div className="label">{label}</div>
      <Popover.Root modal open={open} onOpenChange={setOpen}>
        <Popover.Trigger className="choice-trigger" aria-label={label}>
          {icon}
          <span className="choice-text">{value}</span>
          <ChevronDown className="choice-chevron" />
        </Popover.Trigger>
        <Popover.Portal>
          <Popover.Content
            aria-label={label}
            sideOffset={6}
            collisionPadding={12}
            align="start"
            className="choice-popup search-popup"
          >
            <Command
              label={label}
              loop
              defaultValue={value}
              filter={(name, q) =>
                normalize(name).includes(normalize(q)) ? 1 : 0
              }
            >
              <div className="choice-search">
                <Search />
                <Command.Input placeholder="Tìm tỉnh, thành phố…" />
              </div>
              <Command.List className="choice-list">
                <Command.Empty>Không tìm thấy tỉnh, thành phố</Command.Empty>
                {items.map((item) => (
                  <Command.Item
                    key={item.value}
                    value={item.value}
                    className="choice-item"
                    data-current={item.value === value}
                    onSelect={() => {
                      onChange(item.value);
                      setOpen(false);
                    }}
                  >
                    <ChoiceText item={item} showDetail />
                    {item.value === value && (
                      <span className="choice-check">
                        <Check />
                      </span>
                    )}
                  </Command.Item>
                ))}
              </Command.List>
            </Command>
          </Popover.Content>
        </Popover.Portal>
      </Popover.Root>
    </div>
  );
}
