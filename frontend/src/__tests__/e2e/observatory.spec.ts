import { test, expect } from "@playwright/test";

test("pipeline diagram renders and can be left again", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("tab", { name: "Observatory" }).click();
  await page.getByRole("tab", { name: "Pipeline Diagram" }).click();
  await expect(page.locator("svg#pipeline-mermaid")).toBeVisible({ timeout: 15000 });

  await page.getByRole("tab", { name: "Embeddings" }).click();
  await expect(page.getByRole("button", { name: "Refresh" })).toBeVisible({ timeout: 15000 });
});
