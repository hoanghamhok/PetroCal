import { test, expect } from "@playwright/test";
import { fmt } from "../lib/calc";
import { benchmark } from "../lib/engine";
import models from "../models/engine.json";
test.use({
  isMobile: true,
  hasTouch: true,
  viewport: { width: 360, height: 800 },
});
test("Xe trước 2000 có sẵn dung tích và chỉ áp dụng khi người dùng chọn", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByLabel("Dòng xe", { exact: true }).tap();
  await page.getByLabel("Tìm kiếm xe").fill("dream 1997");
  await page.locator(".vehicle-row").filter({ hasText: "Super Dream" }).tap();
  await expect(page.getByLabel("Mức tiêu hao", { exact: true })).toHaveValue(
    "",
  );
  await page.getByRole("button", { name: "Đo hoặc ước lượng tiêu hao" }).tap();
  await page.getByRole("button", { name: "Theo dung tích" }).tap();
  await expect(page.getByLabel("Dung tích động cơ (cc)")).toHaveValue("97");
  await expect(
    page.getByRole("button", { name: "Dùng mức tham khảo" }),
  ).toBeVisible();
});
test("Ô tô thiếu mức tiêu hao được ước lượng theo dung tích và hãng", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Ô tô", exact: true }).tap();
  await page.getByLabel("Dòng xe", { exact: true }).tap();
  await page.getByLabel("Tìm kiếm xe").fill("ford focus titanium 2013");
  await page
    .locator(".vehicle-row")
    .filter({ hasText: "Ford Focus" })
    .first()
    .tap();
  await page.getByRole("button", { name: "Đo hoặc ước lượng tiêu hao" }).tap();
  await page.getByRole("button", { name: "Theo dung tích" }).tap();
  const input = page.getByLabel("Dung tích động cơ (cc)");
  await expect(input).toHaveValue("1999");
  await expect(page.locator(".rate-summary b")).toHaveText(
    fmt(benchmark(models.car, 1999, "ford")!.rate) + " L/100 km",
  );
  await expect(page.getByText("theo dữ liệu hãng Ford")).toHaveCount(
    models.car.useBrand ? 1 : 0,
  );
});
test("Xe cũ có thể dùng mức tham khảo hoặc đo theo số km thực tế", async ({
  page,
}) => {
  await page.goto("/");
  const field = (name: string) => page.getByLabel(name, { exact: true });
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await field("Dòng xe").tap();
  await field("Tìm kiếm xe").fill("wave 2006");
  await page
    .locator(".vehicle-row")
    .filter({ hasText: "Honda Wave" })
    .first()
    .tap();
  await expect(field("Mức tiêu hao")).toHaveValue("");
  await button("Đo hoặc ước lượng tiêu hao").tap();
  await button("Theo dung tích").tap();
  await field("Dung tích động cơ (cc)").fill("9999");
  await expect(page.getByText(/Chưa đủ mẫu gần/)).toBeVisible();
  await expect(button("Dùng mức tham khảo")).toHaveCount(0);
  await field("Dung tích động cơ (cc)").fill("110");
  await expect(page.getByText(/Chưa đủ dữ liệu kiểm chứng/)).toBeVisible();
  await button("Dùng mức tham khảo").tap();
  await expect(field("Mức tiêu hao")).not.toHaveValue("");
  await expect(page.locator(".rate-tools")).toContainText("110 cc");
  await expect(page.locator(".rate-range")).toContainText("₫");
  await field("Giá nhiên liệu").fill("20000");
  await field("Quãng đường").fill("100");
  await button("Đo hoặc ước lượng tiêu hao").tap();
  await field("ODO đầu (km)").fill("12000");
  await field("ODO cuối (km)").fill("12100");
  await field("Đã đổ (lít)").fill("2");
  await button("Lưu và áp dụng").tap();
  await expect(page.locator(".result strong")).toHaveText("40.000 ₫");
  await expect(page.locator(".rate-range")).toHaveCount(0);
  await page.reload();
  await expect(field("Mức tiêu hao")).toHaveValue("2");
  await button("Đo hoặc ước lượng tiêu hao").tap();
  await expect(field("ODO đầu (km)")).toHaveValue("12100");
  await field("ODO cuối (km)").fill("12400");
  await field("Đã đổ (lít)").fill("9");
  await button("Lưu và áp dụng").tap();
  await expect(page.locator(".result strong")).toHaveText("55.000 ₫");
  await field("Giao thông").tap();
  await page.getByRole("option", { name: "Ùn tắc nghiêm trọng" }).tap();
  await expect(page.locator(".result strong")).toHaveText("55.000 ₫");
  await page.locator(".modes button").last().tap();
  await field("Ngân sách").fill("55000");
  await expect(page.locator(".result strong")).toHaveText("100 km");
  await expect(page.locator(".rows")).not.toContainText("Ùn tắc");
  await field("Dòng xe").tap();
  await field("Tìm kiếm xe").fill("vision 2015");
  await page
    .locator(".vehicle-row")
    .filter({ hasText: "Honda Vision" })
    .first()
    .tap();
  await expect(field("Mức tiêu hao")).toHaveValue("");
  await button("Đo hoặc ước lượng tiêu hao").tap();
  await expect(field("ODO đầu (km)")).toHaveValue("");
});
