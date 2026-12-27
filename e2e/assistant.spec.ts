import { expect, test } from "@playwright/test";

// Câu trả lời ở đây là giả, để kiểm tra giao diện mà không cần mô hình AI.
const reply = {
  answer: "Đi 300 km hết 106.863 đ.",
  refused: false,
  sources: [
    {
      title: "Thông tư 30/2026/TT-BXD",
      url: "https://example.com/tt30.pdf",
      section: "Phụ lục V",
      page: 55,
    },
  ],
};

for (const width of [1366, 390])
  test("Hỏi trợ lý " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 820 });
    let status = 200;
    await page.route("**/api/chat", (route) =>
      route.fulfill({
        status,
        json: status === 200 ? reply : { error: "Trợ lý đang bận." },
      }),
    );
    await page.goto("/");
    await expect(page.locator(".result strong")).toBeVisible();
    const menu = page.getByRole("button", { name: "Menu", exact: true });
    if (await menu.isVisible()) await menu.click();
    const open = page.getByRole("button", { name: "Hỏi trợ lý", exact: true });
    test.skip(!(await open.count()), "Cần đặt ASSISTANT_URL");
    await open.first().click();

    const input = page.getByLabel("Câu hỏi", { exact: true });
    await input.fill("Air Blade 2019 đi 300 km hết bao nhiêu?");
    await input.press("Enter");
    await expect(page.locator(".chat-answer")).toContainText("106.863 đ");
    await expect(page.locator(".chat-sources a")).toHaveAttribute(
      "href",
      "https://example.com/tt30.pdf#page=55",
    );
    await expect(page.locator(".chat-sources")).toContainText("trang 55");
    await expect(input).toHaveValue("");

    status = 502;
    await input.fill("Giá xăng E5 hôm nay?");
    await page.getByRole("button", { name: "Gửi", exact: true }).click();
    await expect(page.getByRole("alert")).toHaveText("Trợ lý đang bận.");
    await expect(page.locator(".chat-turn")).toHaveCount(2);
  });
