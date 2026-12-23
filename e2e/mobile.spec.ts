import { expect, test } from "@playwright/test";

test.use({ isMobile: true, hasTouch: true, reducedMotion: "reduce" });

test("Chọn nhanh xe cũ, nhập năm và nhớ mức tiêu hao", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 760 });
  await page.goto("/");
  const field = (name: string) => page.getByLabel(name, { exact: true });
  const picker = field("Dòng xe");
  const rate = field("Mức tiêu hao");
  await picker.tap();
  await field("Đời xe").fill("2006");
  await field("Tìm kiếm xe").fill("wave");
  await page
    .locator(".vehicle-row")
    .filter({ hasText: "Honda Wave" })
    .first()
    .tap();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(rate).toHaveValue("");
  await rate.fill("2,1");
  await picker.tap();
  await page.getByRole("dialog").getByText("Ô tô", { exact: true }).tap();
  await field("Tìm kiếm xe").fill("2006 Innova G");
  await page
    .locator(".vehicle-row")
    .filter({ hasText: "Toyota Innova G" })
    .first()
    .tap();
  await expect(rate).toHaveValue("9,5");
  await page.reload();
  await expect(picker).toContainText("Innova G");
  await picker.tap();
  await field("Tìm kiếm xe").fill("wave 2006");
  await page
    .locator(".vehicle-row")
    .filter({ hasText: "Honda Wave" })
    .first()
    .tap();
  await expect(rate).toHaveValue("2,1");
});

for (const width of [320, 390, 430]) {
  test("Thao tác chạm " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: width === 320 ? 640 : 844 });
    await page.goto("/");
    const bar = page.locator(".mobileTotal");
    const trip = page.locator(".journey");
    const option = (name: string) =>
      page.getByRole("option", { name, exact: true });
    const field = (name: string) => page.getByLabel(name, { exact: true });
    const btn = (name: string) =>
      page.getByRole("button", { name, exact: true });
    await expect(trip).toBeInViewport({ ratio: 1 });
    await btn("10 km").tap();
    await expect(field("Quãng đường")).toHaveValue("10");
    await btn("Khứ hồi").tap();
    await expect(page.locator(".stats")).toContainText("20 km");
    await bar.tap();
    await expect(bar).toContainText("Chỉnh sửa");
    await expect(page.locator(".stats")).toBeInViewport();
    await bar.tap();
    await expect(trip).toBeInViewport({ ratio: 1 });
    await page.locator(".modes button").last().tap();
    await page.locator(".presets button").first().tap();
    await expect(field("Ngân sách")).toHaveValue("20.000");
    await page.locator(".modes button").first().tap();
    await field("Giao thông").tap();
    await expect(option("Ùn tắc nghiêm trọng")).toBeInViewport({ ratio: 1 });
    await option("Đông xe").tap();
    await expect(field("Giao thông")).toHaveText("Đông xe");
    await field("Loại đường").tap();
    await expect(option("Cao tốc")).toHaveCount(0);
    await option("Nội đô").tap();
    await field("Loại nhiên liệu").tap();
    await expect(page.getByRole("listbox")).toContainText("₫/L");
    await page.getByRole("option").nth(1).tap();
    await field("Dòng xe").tap();
    await field("Hãng xe").tap();
    await option("Honda").tap();
    await field("Đời xe").tap();
    await option("2025").tap();
    await expect(page.locator(".catalogue")).toContainText("Vision");
    await btn("Đóng").tap();
    await page.locator(".location").tap();
    await btn("Tỉnh / Thành phố").tap();
    await page.getByPlaceholder("Tìm tỉnh, thành phố…").fill("da nang");
    await page.getByRole("option", { name: /Đà Nẵng/ }).tap();
    await expect(btn("Áp dụng")).toBeDisabled();
    await btn("Vùng 2").tap();
    await btn("Áp dụng").tap();
    await expect(page.locator(".location")).toContainText("Đà Nẵng");
    await btn("Chế độ tối").tap();
    await btn("Xem bảng giá xăng dầu").tap();
    await expect(page.getByRole("dialog")).toBeVisible();
    await btn("Đóng").tap();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
  });
}
