// 개발용 웹앱 화면을 캡처하는 스크립트. 막힌 CDN 파일은 dev/setup_cloud.sh가 받아 둔 것으로 대신 준다
// 사용법: node dev/shot.js <경로> <저장할 png>
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const BASE = "http://127.0.0.1:5050";
const CDN = path.join(process.env.DHO_DEV_DIR || "/tmp/dho-dev", "cdn");
const [target, out] = process.argv.slice(2);

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1300, height: 1000 }, deviceScaleFactor: 2 });
  page.on("pageerror", (e) => console.log("스크립트 오류:", e.message));
  // 허용 계정 전용 화면은 웹앱을 띄울 때 준 ADMIN_TOKEN=dev로 연다
  await page.route(`${BASE}/**`, (r) => r.continue({ headers: { ...r.request().headers(), authorization: "Bearer dev" } }));
  await page.route("https://cdn.jsdelivr.net/npm/**", (r) => {
    const [pkg, ...rest] = new URL(r.request().url()).pathname.replace("/npm/", "").split("/");
    const file = path.join(CDN, pkg, "package", ...rest);
    return fs.existsSync(file) ? r.fulfill({ path: file }) : r.abort();
  });
  const res = await page.goto(BASE + target);
  await page.screenshot({ path: out, fullPage: true });
  console.log(res.status(), page.url(), "→", out);
  await browser.close();
})();
