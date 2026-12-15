const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const assert = require("node:assert/strict");
const base = "http://127.0.0.1:4386";
const pass = "SpotterXDemo123";
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.BROWSER_PATH,
    args: ["--disable-background-networking", "--no-sandbox"],
  });
  console.log("Browser", browser.version());
  try {
    async function context() {
      const c = await browser.newContext({
        viewport: { width: 390, height: 844 },
      });
      await c.route("**/*", (r) =>
        new URL(r.request().url()).origin === base ? r.continue() : r.abort(),
      );
      return c;
    }
    async function session(role, alias = role, pw = pass) {
      const c = await context();
      let res = await c.request.post(
        base + "/api/v1/auth/" + (role === "admin" ? "admin/" : "") + "login",
        { data: { email: alias + "@example.com", password: pw } },
      );
      assert.equal(res.status(), 200);
      return c;
    }
    const owner = await session("owner");
    const page = await owner.newPage();
    page.setDefaultTimeout(6000);
    const goto = (path) => page.goto(base + path);
    await goto("/progress");
    await page.getByRole("heading", { name: /Latest BMI/ }).waitFor();
    console.log("PASS owner live progress");
    for (const weight of ["73", "74"]) {
      await page.getByRole("link", { name: /today’s measurements/ }).click();
      await page.getByRole("button", { name: /Edit member/ }).click();
      const w = page.locator("input[name=weight]");
      await w.fill("401");
      await page.getByText("Enter a value between 20 and 400 kg.").waitFor();
      await w.fill(weight);
      await page.getByRole("button", { name: /Save changes/ }).click();
      await page.getByText("Member details updated.").waitFor();
      await page.getByRole("link", { name: "View fitness progress" }).click();
      await page.getByText(new RegExp(weight + " kg ·")).waitFor();
      assert.equal(await page.locator("tbody tr").count(), 2);
    }
    await page.reload();
    await page.getByRole("heading", { name: "Latest BMI · 25" }).waitFor();
    assert.equal(await page.locator("app-chart circle").count(), 2);
    assert.equal(
      await page.locator("tbody tr").last().locator("td").nth(1).innerText(),
      "74",
    );
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    console.log(
      "PASS today add, inline validation, correction, unique date, BMI, chart, reload and 390px layout",
    );
    const member = await session("member"),
      old = await session("member");
    const p = await member.newPage();
    p.setDefaultTimeout(6000);
    await p.goto(base + "/progress?member=5");
    await p
      .getByText("This member is unavailable in your workspace.")
      .waitFor();
    await p.route("**/api/v1/progress/*", (r) =>
      r.fulfill({ status: 503, json: { detail: "Retry fixture" } }),
    );
    await p.goto(base + "/progress");
    await p.getByRole("button", { name: "Retry", exact: true }).waitFor();
    await p.unroute("**/api/v1/progress/*");
    await p.getByRole("button", { name: "Retry", exact: true }).click();
    await p.getByText("Latest BMI · 25").waitFor();
    const empty = await session("member", "memberb");
    const e = await empty.newPage();
    await e.goto(base + "/progress");
    await e.getByText("No measurements recorded.").waitFor();
    console.log("PASS denied selection, 503 retry, member B empty history");
    await p.goto(base + "/settings");
    await p.getByLabel("Name", { exact: true }).fill("QA Member");
    await p.getByLabel("Avatar style").selectOption("bottts");
    await p.getByRole("button", { name: "Save profile" }).click();
    await p.getByText("Profile saved.").waitFor();
    await p.reload();
    assert.equal(
      await p.getByLabel("Name", { exact: true }).inputValue(),
      "QA Member",
    );
    await p.locator("app-profile app-avatar").getByText("QM").waitFor();
    await p.getByLabel("Current password").fill("wrong");
    await p.getByLabel("New password").fill("DemoChanged12345");
    await p
      .getByRole("button", { name: "Change password", exact: true })
      .click();
    await p.getByText("Your current password is incorrect.").waitFor();
    await p.getByLabel("Current password").fill(pass);
    await p
      .getByRole("button", { name: "Change password", exact: true })
      .click();
    await p.getByText(/Other sessions have been signed out/).waitFor();
    assert.equal(
      (await old.request.get(base + "/api/v1/auth/me")).status(),
      401,
    );
    assert.equal(
      (await member.request.get(base + "/api/v1/auth/me")).status(),
      200,
    );
    await p.getByLabel("Current password").fill("DemoChanged12345");
    await p.getByLabel("New password").fill(pass);
    await Promise.all([
      p.waitForResponse(
        (r) => r.url().endsWith("change-password") && r.status() === 200,
      ),
      p.getByRole("button", { name: "Change password", exact: true }).click(),
    ]);
    console.log(
      "PASS profile, failed avatar initials, wrong and correct password, old session rejected and new session valid",
    );
    const cdp = await member.newCDPSession(p);
    console.log(
      "Installability",
      JSON.stringify(await cdp.send("Page.getInstallabilityErrors")),
    );
    await member.setOffline(true);
    await p.getByText(/You’re offline/).waitFor();
    await member.setOffline(false);
    await p.route("**/api/v1/platform/config", (r) =>
      r.fulfill({ json: { testing: 1, csrf_cookie_name: "x invalid" } }),
    );
    await p.goto(base + "/login");
    await p.getByText(/Account configuration is unavailable/).waitFor();
    await p.unroute("**/api/v1/platform/config");
    await p.getByRole("button", { name: "Retry configuration" }).click();
    await p
      .getByRole("button", { name: "Retry configuration" })
      .waitFor({ state: "detached" });
    await p.route("**/api/v1/platform/config", () => {});
    await p.reload({ waitUntil: "domcontentloaded" });
    await p
      .getByText(/Account configuration is unavailable/)
      .waitFor({ timeout: 9000 });
    console.log(
      "PASS offline banner, invalid config fallback and retry, five-second startup timeout",
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e.message);
  process.exitCode = 1;
});
