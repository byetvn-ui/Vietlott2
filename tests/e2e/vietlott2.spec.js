const { test: base, expect } = require("@playwright/test");

const test = base.extend({
  app: async ({ page }, use) => {
    const runtimeErrors = [];
    page.on("pageerror", error => runtimeErrors.push(error.stack || error.message));

    await page.goto("/", { waitUntil: "domcontentloaded" });
    await expect(page.locator("#tabs")).toBeVisible();
    await expect(page.locator("#gp button[data-g='655']")).toHaveAttribute("aria-pressed", "true");
    await use({ page, runtimeErrors });

    expect(runtimeErrors, "uncaught browser JavaScript errors").toEqual([]);
  }
});

test("legacy six-tab navigation remains usable", async ({ app }) => {
  const { page } = app;
  const expected = ["check", "pred", "lab", "stats", "hist", "tools"];

  await expect(page.locator(".tab")).toHaveCount(6);
  for (const tab of expected) {
    await page.locator(`.tab[data-t="${tab}"]`).click();
    await expect(page.locator(`#t-${tab}`)).toBeVisible();
    await expect(page.locator(`.tab[data-t="${tab}"]`)).toHaveAttribute("aria-selected", "true");
  }

  // Switching back to Dò số must keep its key legacy controls mounted.
  await page.locator('.tab[data-t="check"]').click();
  await expect(page.locator("#nums")).toBeVisible();
  await expect(page.locator("#rndBtn")).toBeVisible();
  await expect(page.locator("#goBtn")).toBeVisible();
});

test("all three game selectors update the active game", async ({ app }) => {
  const { page } = app;
  for (const game of ["645", "655", "535"]) {
    await page.locator(`#gp button[data-g="${game}"]`).click();
    await expect(page.locator(`#gp button[data-g="${game}"]`)).toHaveAttribute("aria-pressed", "true");
    await expect(page.locator("#dataline")).not.toBeEmpty();
  }
});

test("v3 Lab loads analytics, evaluation and five previews for every game", async ({ app }) => {
  const { page } = app;
  await page.locator('.tab[data-t="lab"]').click();
  await expect(page.locator("#t-lab")).toBeVisible();
  await page.locator("#labV3 > summary").click();
  await expect(page.locator("#labV3")).toHaveAttribute("open", "");

  for (const game of ["655", "645", "535"]) {
    if (game !== "655") await page.locator(`#gp button[data-g="${game}"]`).click();
    await expect(page.locator("#labV3Status")).toContainText(`Game ${game}`);
    await expect(page.locator("#labV3Analytics")).toContainText("Nguồn:");
    await expect(page.locator("#labV3Evaluation")).toContainText("Walk-forward");
    await expect(page.locator("#labV3Prediction .v3-ticket")).toHaveCount(5);
    await expect(page.locator("#labV3Prediction .legacy-method--cage .legacy-ticket")).toHaveCount(5);
    await expect(page.locator("#labV3Prediction .legacy-method--hard .legacy-ticket")).toHaveCount(5);
    await expect(page.locator("#labV3Evaluation #labV3LegacyEvaluation")).toContainText("Hard − Lồng cầu");
  }
});

test("v3 snapshot files are reachable and schema-consistent", async ({ app }) => {
  const { page } = app;
  const result = await page.evaluate(async () => {
    const paths = [
      "analytics_v3.json",
      "evaluation_v3.json",
      "predictions_v3_preview.json"
    ];
    const output = {};
    for (const path of paths) {
      const response = await fetch(path, { cache: "no-store" });
      output[path] = { status: response.status, body: response.ok ? await response.json() : null };
    }
    const datasets = window.LOTTO_DATA?.games || {};
    output.__data = Object.fromEntries(Object.entries(datasets).map(([game, value]) => {
      const rows = value.rows || [];
      const latest = rows[0] || null;
      return [game, {
        count: rows.length,
        latest: latest ? (game === "535" ? latest.d + "T" + latest.h : latest.d) : null
      }];
    }));
    return output;
  });

  for (const path of ["analytics_v3.json", "evaluation_v3.json", "predictions_v3_preview.json"]) {
    expect(result[path].status, path).toBe(200);
  }
  expect(result["analytics_v3.json"].body.schema_version).toBe(3);
  expect(result["evaluation_v3.json"].body.schema_version).toBe(3);
  expect(result["predictions_v3_preview.json"].body.engine_version).toBe(3);

  for (const game of ["655", "645", "535"]) {
    const source = result.__data[game];
    expect(source.count, game + " source row count").toBeGreaterThan(0);
    expect(result["analytics_v3.json"].body.games[game].draw_count).toBe(source.count);
    expect(result["analytics_v3.json"].body.games[game].latest_draw).toBe(source.latest);
    const minTraining = result["evaluation_v3.json"].body.games[game].minimum_training_draws;
    expect(result["evaluation_v3.json"].body.games[game].draws_evaluated).toBe(source.count - minTraining);
    const preview = result["predictions_v3_preview.json"].body.games[game];
    expect(preview.source_latest_draw).toBe(source.latest);
    const tickets = preview.tickets;
    expect(tickets).toHaveLength(5);
    const mainCount = game === "535" ? 5 : 6;
    for (const ticket of tickets) {
      expect(ticket.numbers).toHaveLength(mainCount);
      expect(new Set(ticket.numbers).size).toBe(mainCount);
      if (game === "655") {
        expect(ticket.bonus).not.toBeNull();
        expect(ticket.numbers).not.toContain(ticket.bonus);
      }
      if (game === "535") {
        expect(ticket.bonus).toBeGreaterThanOrEqual(1);
        expect(ticket.bonus).toBeLessThanOrEqual(12);
      }
    }
  }
});

test("service worker installs the current cache and includes the v3 module", async ({ app }) => {
  const { page } = app;
  const state = await page.evaluate(async () => {
    if (!("serviceWorker" in navigator)) return { supported: false };
    const registration = await navigator.serviceWorker.ready;
    const names = await caches.keys();
    const cache = await caches.open("vietlott-v10");
    const v3 = await cache.match(new URL("v3_lab.js", location.href).href);
    const index = await cache.match(new URL("index.html", location.href).href);
    return {
      supported: true,
      scope: registration.scope,
      active: Boolean(registration.active),
      names,
      cachedV3Module: Boolean(v3),
      cachedIndex: Boolean(index)
    };
  });
  expect(state.supported).toBe(true);
  expect(state.active).toBe(true);
  expect(state.names).toContain("vietlott-v10");
  expect(state.cachedV3Module).toBe(true);
  expect(state.cachedIndex).toBe(true);
});

test("mobile and desktop layouts keep primary navigation visible", async ({ app }) => {
  const { page } = app;
  for (const viewport of [{ width: 390, height: 844 }, { width: 1280, height: 900 }]) {
    await page.setViewportSize(viewport);
    await expect(page.locator("#tabs")).toBeVisible();
    await expect(page.locator("#gp")).toBeVisible();
    await page.locator('.tab[data-t="hist"]').click();
    await expect(page.locator("#t-hist")).toBeVisible();
    await page.locator('.tab[data-t="check"]').click();
    await expect(page.locator("#t-check")).toBeVisible();
  }
});
