import { z } from "zod";
export const rateSchema = z.object({
  name: z.string().min(2),
  prices: z.tuple([z.number().int().positive(), z.number().int().positive()]),
  changes: z.tuple([z.number().int(), z.number().int()]),
});
export type Rate = z.infer<typeof rateSchema>;
export type Board = {
  rates: Rate[];
  day: string;
  checked: string;
  source: string;
  official: string | null;
  warning?: string;
};
export const regionSource =
  "https://www.petrolimex.com.vn/ndi/huong-dan-tieu-dung/danh-muc-dia-ban-vung-2-tu-ngay-02-7-2026.html";
const second =
  "Cao Bằng|Lai Châu|Điện Biên|Tuyên Quang|Lào Cai|Sơn La|Lạng Sơn|Ninh Bình|Thanh Hóa|Nghệ An|Hà Tĩnh|Quảng Trị|Gia Lai|Đắk Lắk|Lâm Đồng|An Giang|Cà Mau".split(
    "|",
  );
const mixed =
  "Thái Nguyên|Bắc Ninh|Phú Thọ|Hưng Yên|Đà Nẵng|Khánh Hòa|Đồng Tháp|Vĩnh Long|Cần Thơ|Quảng Ngãi".split(
    "|",
  );
export const provinces = [
  ...second,
  ...mixed,
  "Hà Nội",
  "Hải Phòng",
  "Quảng Ninh",
  "Huế",
  "TP. Hồ Chí Minh",
  "Đồng Nai",
  "Tây Ninh",
].sort((a, b) => a.localeCompare(b, "vi"));
export function zoneOf(place: string) {
  return mixed.includes(place) ? null : second.includes(place) ? 1 : 0;
}
export const dateVN = (s: string) => s.split("-").reverse().join("/");
export const timeVN = (s: string) =>
  new Date(s).toLocaleString("vi-VN", {
    timeZone: "Asia/Ho_Chi_Minh",
    hour: "2-digit",
    minute: "2-digit",
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
