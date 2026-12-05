import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { chromium } from "playwright";

const BASE_URL = process.env.FRONTEND_URL || "http://127.0.0.1:3000";
const SCREENSHOT_DIR = path.resolve("frontend/e2e/screenshots");

const PRESET_NAMES = [
  "Easy: 2+2",
  "Policy RAG: Leave rules",
  "High-Risk Math: Compound ROI",
  "Escalation Trigger: Ambiguous edge case",
];

async function run() {
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
  const browser = await chromium.launch({ headless: true });

  try {
    // 1. Desktop checks (1440x900)
    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 },
    });
    const page = await context.newPage();
    const consoleErrors = [];
    page.on("pageerror", (err) => consoleErrors.push(err.message));
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });

    await page.goto(BASE_URL, { waitUntil: "networkidle" });

    // Wait for backend health to come online
    await page.getByText(/OK · (simulated|live|degraded)/i).waitFor({
      timeout: 15_000,
    });

    // 2. Run all 4 presets and verify Output node becomes active
    for (const label of PRESET_NAMES) {
      await page.getByRole("button", { name: label }).click();
      await page.getByRole("button", { name: "Run Inference" }).click();
      await page.getByRole("button", { name: "Run again" }).waitFor({
        timeout: 30_000,
      });

      const outputBtn = page.getByRole("button", {
        name: "Inspect Output step",
      });
      const outputClasses = await outputBtn.getAttribute("class");
      assert.ok(
        outputClasses && !outputClasses.includes("opacity-45"),
        `Output node should be active for preset: ${label}`
      );
    }

    // 3. Escalation preset (just ran last): amber escalation node + no strong weak citations
    const escNode = page.getByRole("button", {
      name: "Inspect Escalation / Verifier step",
    });
    const escClasses = await escNode.getAttribute("class");
    assert.ok(
      escClasses && escClasses.includes("amber"),
      "Escalation node should be highlighted in amber"
    );
    const strongRagCount = await page
      .getByText(/RAG Sources \([1-9]\d*\)/)
      .count();
    assert.equal(
      strongRagCount,
      0,
      "Ambiguous escalation preset should show no strong RAG citations"
    );

    // 4. "Run again" produces a cache hit badge
    await page.getByRole("button", { name: "Run again" }).click();
    await page.getByText(/CACHE HIT/i).first().waitFor({ timeout: 15_000 });

    // 5. Benchmark shows all rows, accuracy badge only in benchmark card
    await page.getByRole("button", { name: "Run Benchmark" }).click();
    await page.getByText(/% accuracy/i).waitFor({ timeout: 60_000 });
    const accuracyMatches = await page.getByText(/accuracy/i).allTextContents();
    const badgeCount = accuracyMatches.filter((t) =>
      /\d+(\.\d+)?%\s*accuracy|accuracy:\s*\d+/i.test(t)
    ).length;
    assert.equal(
      badgeCount,
      1,
      `Expected accuracy badge only once, found ${badgeCount}`
    );

    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "desktop.png"),
      fullPage: true,
    });
    assert.equal(
      consoleErrors.length,
      0,
      `Unexpected console/page errors: ${consoleErrors.join("; ")}`
    );
    await context.close();

    // 6. Mobile viewport (390x844) — zero horizontal overflow
    const mobileCtx = await browser.newContext({
      viewport: { width: 390, height: 844 },
    });
    const mobilePage = await mobileCtx.newPage();
    await mobilePage.goto(BASE_URL, { waitUntil: "networkidle" });
    await mobilePage.getByText(/OK · (simulated|live|degraded)/i).waitFor({
      timeout: 15_000,
    });
    const scrollWidth = await mobilePage.evaluate(
      () => document.documentElement.scrollWidth
    );
    assert.equal(
      scrollWidth,
      390,
      `Expected mobile scrollWidth === 390, got ${scrollWidth}`
    );
    await mobilePage.screenshot({
      path: path.join(SCREENSHOT_DIR, "mobile.png"),
      fullPage: true,
    });
    await mobileCtx.close();

    // 7. Stopped backend simulation — "Waking up server" message, not "Failed to fetch"
    const offlineCtx = await browser.newContext({
      viewport: { width: 1440, height: 900 },
    });
    const offlinePage = await offlineCtx.newPage();
    await offlinePage.route("**/api/**", (route) =>
      route.abort("connectionrefused")
    );
    await offlinePage.goto(BASE_URL, { waitUntil: "domcontentloaded" });
    await offlinePage.getByText(/Waking up server/i).waitFor({ timeout: 10_000 });
    const bodyText = await offlinePage.evaluate(() => document.body.innerText);
    assert.ok(
      !bodyText.includes("Failed to fetch"),
      "Offline view must not display raw 'Failed to fetch'"
    );
    await offlineCtx.close();

    console.log("All 7 NeuroRoute Playwright smoke checks passed.");
  } finally {
    await browser.close();
  }
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
