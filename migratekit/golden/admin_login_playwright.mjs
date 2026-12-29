// 可选 Playwright 冒烟：在真实浏览器里登录旧管理页并截图。
// 用法：
//   node migratekit/golden/admin_login_playwright.mjs <base_url> <out_dir>
// 环境变量：
//   PLAYWRIGHT_CORE_PATH  playwright-core 包目录（必需）
//   PLAYWRIGHT_EXECUTABLE 浏览器可执行文件（默认本机 Edge）
import { createRequire } from "module";
import fs from "fs";
import path from "path";

const require = createRequire(import.meta.url);
const pwPath = process.env.PLAYWRIGHT_CORE_PATH;
if (!pwPath) {
  console.error("PLAYWRIGHT_CORE_PATH is required");
  process.exit(2);
}
const { chromium } = require(pwPath);
const base = process.argv[2] || "http://127.0.0.1:9001";
const outDir = process.argv[3] || "var/playwright";
fs.mkdirSync(outDir, { recursive: true });

const browser = await chromium.launch({
  executablePath: process.env.PLAYWRIGHT_EXECUTABLE || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  headless: true,
});
const page = await browser.newPage({ viewport: { width: 1100, height: 700 } });
await page.goto(base + "/admin", { waitUntil: "load" });
const loginTitle = await page.title();
const loginHeading = await page.textContent("h1");
await page.screenshot({ path: path.join(outDir, "01_old_admin_login.png"), fullPage: true });
await page.fill('input[name="email"]', "admin@example.test");
await page.fill('input[name="password"]', "TicketKit#2026");
await Promise.all([page.waitForNavigation({ waitUntil: "load" }), page.click('button[type="submit"]')]);
const dashTitle = await page.title();
const dashHeading = await page.textContent("h1");
const dashUrl = page.url();
const counts = await page.textContent("#counts");
await page.screenshot({ path: path.join(outDir, "02_old_admin_dashboard.png"), fullPage: true });
await browser.close();
const ok = dashHeading.includes("旧管理后台") && dashUrl.endsWith("/admin/dashboard") && counts.includes("工单");
console.log(JSON.stringify({ ok, loginTitle, loginHeading, dashTitle, dashHeading, dashUrl, counts }, null, 2));
process.exit(ok ? 0 : 1);
