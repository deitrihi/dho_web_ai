// 확장 프로그램 동작 테스트 — 가상 ssjoy 화면과 가상 사이트로 보내기, 로그인 뒤 채우기, 자동 저장과 멈춤, 주소 미설정을 확인한다
// 사용법: node dev/test_extension.js [화면을 저장할 폴더]
const assert = require("assert");
const fs = require("fs");
const http = require("http");
const os = require("os");
const path = require("path");
const { chromium } = require("playwright");

const shots = process.argv[2];
const DETAIL = `<!DOCTYPE html><meta charset="utf-8"><h2>가상 화면</h2><div class="dhoinfoRead"><div class="readHeader">
<h1><span class="infoType">장비품</span>시험용 모자</h1></div><div class="readBody"></div>
<div class="readFooter"><a href="/dho/equipment">목록</a></div></div>`;
const LIST = `<!DOCTYPE html><meta charset="utf-8"><div class="dhoinfoList"><table><tbody>
<tr><td class="infoName"><a href="/dho/equipment/321">시험용 모자</a><span class="mark gender">♀</span> </td><td class="skill"><a href="/dho/skill/1">검술</a> +3</td></tr>
<tr><td class="infoName"><a href="/dho/equipment/322">시험용 장화</a> </td><td class="skill"><a href="/dho/skill/2">돌격</a> +3</td></tr></tbody></table></div>`;

(async () => {
  let loggedIn = true;
  let notice = ""; // 채운 화면에 나오는 안내
  const posts = []; // '칸 채우기'
  const saves = []; // '저장'
  const server = http.createServer((req, res) => {
    const url = new URL(req.url, "http://x");
    const html = (body) => { res.setHeader("content-type", "text/html; charset=utf-8"); res.end(`<!DOCTYPE html><body>${body}`); };
    const go = (to) => { res.writeHead(302, { location: to }); res.end(); };
    if (req.method === "POST") {
      let body = "";
      req.on("data", (d) => { body += d; });
      req.on("end", () => { 
        const form = new URLSearchParams(body);
        if (!form.has("fill")) { saves.push(form); return go(`/equipment/${form.get("item_id")}`); }
        posts.push([url.pathname, form]);
        html(`<form method="post"><textarea id="f-paste" name="paste_html"></textarea><button type="submit" name="fill" value="1">칸 채우기</button></form>
              <div class="alert-info">채웠음 ${notice}</div>
              <form method="post"><input type="hidden" name="paste_html" value="x"><input name="item_id" value="${form.get("item_id")}">
              <button type="submit">저장</button></form>`);
      });
    } else if (url.pathname === "/login") { loggedIn = true; go(url.searchParams.get("next")); }
    else if (url.pathname.startsWith("/public")) html("공개 화면");
    else if (!loggedIn) go("/public");
    else if (url.pathname === "/equipment/new") {
      html(`<form method="post"><input type="hidden" name="item_id"><textarea id="f-paste" name="paste_html"></textarea>
            <button name="fill" value="1">칸 채우기</button></form><form method="post"><button>저장</button></form>`);
    } else html("붙여넣기 없음");
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const site = `http://127.0.0.1:${server.address().port}`;

  // 브라우저의 권한 확인 창은 자동으로 누를 수 없어, 복사본에만 권한을 미리 넣는다
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "dho-ext-"));
  fs.cpSync(path.join(__dirname, "../extension"), dir, { recursive: true });
  const manifest = JSON.parse(fs.readFileSync(path.join(dir, "manifest.json")));
  manifest.host_permissions = ["http://127.0.0.1/*"];
  fs.writeFileSync(path.join(dir, "manifest.json"), JSON.stringify(manifest));

  const ctx = await chromium.launchPersistentContext("", {
    channel: "chromium", args: [`--disable-extensions-except=${dir}`, `--load-extension=${dir}`], deviceScaleFactor: 2,
    viewport: { width: 900, height: 500 } });
  try {
    await ctx.route(/ssjoy\.org/, (r) => r.fulfill({ contentType: "text/html", body: new URL(r.request().url()).pathname === "/dho/equipment" ? LIST : DETAIL }));
    const worker = ctx.serviceWorkers()[0] || await ctx.waitForEvent("serviceworker");
    const id = new URL(worker.url()).host;
    // 설치하면 설정 화면이 스스로 열린다
    while (!ctx.pages().some((p) => p.url().endsWith("/options.html"))) await new Promise((r) => setTimeout(r, 100));
    const page = await ctx.newPage();
    const send = async (address) => {
      await page.goto(address);
      await page.click("text=DHO 아카이브로 보내기");
    };
    const waitFor = async (done) => { for (let i = 0; i < 100 && !done(); i++) await page.waitForTimeout(100); assert.ok(done()); };
    const waitPosts = async (n) => { await waitFor(() => posts.length >= n); assert.equal(posts.length, n); };

    await send("https://www.ssjoy.org/dho/equipment/123");
    await page.waitForSelector("text=먼저 사이트 주소를 저장해 주세요");
    assert.equal(posts.length, 0);

    const options = await ctx.newPage();
    await options.goto(`chrome-extension://${id}/options.html`);
    await options.fill("#site", `${site}/quest`);
    await options.click("button");
    await options.waitForSelector("text=저장했습니다");
    assert.equal(await options.inputValue("#site"), site);
    if (shots) await options.screenshot({ path: path.join(shots, "options.png") });

    await send("https://www.ssjoy.org/dho/equipment/123");
    await waitPosts(1);
    let [where, form] = posts[0];
    assert.equal(where, "/equipment/new");
    assert.equal(form.get("item_id"), "123");
    assert.equal(form.get("fill"), "1");
    assert.match(form.get("paste_html"), /^<div class="dhoinfoRead">/);
    assert.doesNotMatch(form.get("paste_html"), /보내기/);
    if (shots) await page.screenshot({ path: path.join(shots, "button.png") });
    await waitFor(() => ctx.pages().some((p) => p.url() === `${site}/equipment/123`));
    await ctx.pages().find((p) => p.url() === `${site}/equipment/123`).waitForSelector("text=저장했습니다");
    assert.deepEqual(saves.map((f) => f.get("item_id")), ["123"]);

    // 확인할 것이 있으면 저장하지 않는다
    for (const [text, reason] of [['<div class="text-danger">읽지 못한 칸: 분류</div>', "읽지 못한 칸이 있어"], ["붙여넣은 이름은 '다른 모자'입니다.", "이름과 달라"]]) {
      notice = text;
      const [stopped] = await Promise.all([ctx.waitForEvent("page"), send("https://www.ssjoy.org/dho/equipment/124")]);
      await stopped.waitForSelector(`text=${reason}`);
      await stopped.waitForTimeout(300);
      assert.equal(saves.length, 1);
    }
    notice = "";
    posts.splice(1);

    // 목록 — 줄마다 버튼 하나, 누른 항목만 열고 그 탭에서 채운다
    const opened = [];
    ctx.on("request", (r) => { if (r.url().includes("ssjoy.org/dho/")) opened.push(new URL(r.url()).pathname); });
    await page.goto("https://www.ssjoy.org/dho/equipment");
    assert.equal(await page.locator("text=보내기").count(), 2);
    if (shots) await page.screenshot({ path: path.join(shots, "list.png") });
    const [tab] = await Promise.all([ctx.waitForEvent("page"), page.locator("text=보내기").first().click()]);
    await waitPosts(2);
    assert.equal(posts[1][1].get("item_id"), "321");
    assert.match(posts[1][1].get("paste_html"), /^<div class="dhoinfoRead">/);
    await tab.waitForSelector("text=저장했습니다");
    assert.equal(saves.at(-1).get("item_id"), "321");
    assert.deepEqual(opened, ["/dho/equipment", "/dho/equipment/321"]);
    // 뒤로 가서 상세 화면이 다시 나와도 또 보내지 않는다
    await tab.evaluate(() => history.go(1 - history.length)); // 한 칸씩 가면 '칸 채우기' 결과 화면이 다시 전송된다
    await tab.waitForSelector("text=DHO 아카이브로 보내기");
    await tab.waitForTimeout(500);
    assert.equal(posts.length, 2);

    loggedIn = false;
    await send("https://www.ssjoy.org/dho/456"); // 주소에 카테고리가 없으면 '목록' 링크에서
    await waitPosts(3);
    assert.equal(posts[2][1].get("item_id"), "456");

    await send("https://www.ssjoy.org/dho/region/789"); // 붙여넣기 칸이 없는 화면
    const last = await ctx.waitForEvent("page", { timeout: 1000 }).catch(() => ctx.pages().at(-1));
    await last.waitForSelector("text=붙여넣는 칸이 없어");
    assert.equal(posts.length, 3);
    console.log("확장 프로그램 테스트 통과");
  } finally {
    await ctx.close();
    server.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
