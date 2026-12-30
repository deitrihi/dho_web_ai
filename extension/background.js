// 받은 상세 HTML을 우리 사이트의 등록 화면에 붙여넣어 칸을 채우고 저장까지 누르는 배경 스크립트
const jobKey = (tabId) => `job${tabId}`;

chrome.action.onClicked.addListener(() => chrome.runtime.openOptionsPage());
chrome.runtime.onInstalled.addListener(({ reason }) => {
  if (reason === "install") chrome.runtime.openOptionsPage();
});

chrome.runtime.onMessage.addListener((job, sender, sendResponse) => {
  (async () => {
    try {
      sendResponse(await send(job, sender.tab));
    } catch (e) {
      sendResponse({ error: `보내지 못했습니다: ${e.message}` });
    }
  })();
  return true;
});

async function send({ category, itemId, html, sameTab }, from) {
  const { site } = await chrome.storage.sync.get("site");
  if (!site || !(await chrome.permissions.contains({ origins: [`${site}/*`] }))) {
    await chrome.runtime.openOptionsPage();
    return { error: "먼저 사이트 주소를 저장해 주세요." };
  }
  // 할 일을 적어 둔 뒤 이동한다(새 탭은 빈 탭으로) — 화면이 먼저 열려 할 일을 놓치지 않게
  const tab = sameTab ? from : await chrome.tabs.create({ url: "about:blank", index: from.index + 1, openerTabId: from.id });
  await chrome.storage.session.set({ [jobKey(tab.id)]: { site, path: `/${category}/new`, itemId, html } });
  await chrome.tabs.update(tab.id, { url: `${site}/${category}/new` });
  return {};
}

chrome.tabs.onUpdated.addListener(async (tabId, change, tab) => {
  if (change.status !== "complete" || !tab.url) return; // 권한이 없는 사이트(구글 로그인 등)는 주소가 보이지 않는다
  const key = jobKey(tabId);
  const { [key]: job } = await chrome.storage.session.get(key);
  if (!job) return;
  const url = new URL(tab.url);
  if (url.origin !== job.site) return;

  const run = async (func, ...args) =>
    (await chrome.scripting.executeScript({ target: { tabId }, func, args }))[0]?.result;

  if (job.step === "save") {
    // '칸 채우기'의 결과 화면 — 이미 있는 항목이면 수정 화면이다
    await chrome.storage.session.remove(key);
    const result = await run(save, job.itemId);
    if (result === "saved") await chrome.storage.session.set({ [key]: { site: job.site, step: "done" } });
    else if (result === "wait") await chrome.storage.session.set({ [key]: job });
  } else if (job.step === "done") {
    // 저장에 성공하면 상세 화면으로 넘어간다. 아니면 등록·수정 화면에 남아 오류가 나온다
    await chrome.storage.session.remove(key);
    if (/^\/[a-zA-Z]+\/\d+$/.test(url.pathname)) await run(note, "저장했습니다.", "#d1e7dd", "#0a3622");
  } else if (url.pathname === job.path) {
    await chrome.storage.session.set({ [key]: { site: job.site, itemId: job.itemId, step: "save" } });
    if (!(await run(fill, job.html, job.itemId))) {
      await chrome.storage.session.remove(key);
      await run(note, "이 화면에는 HTML을 붙여넣는 칸이 없어 채우지 못했습니다.", "#fff3cd", "#664d03");
    }
  } else if (url.pathname.startsWith("/public") && !job.askedLogin) {
    // 로그인하지 않으면 공개 화면으로 넘어간다 — 로그인하고 등록 화면으로 돌아오게 한 번만 보낸다
    await chrome.storage.session.set({ [key]: { ...job, askedLogin: true } });
    await chrome.tabs.update(tabId, { url: `${job.site}/login?next=${encodeURIComponent(job.path)}` });
  }
});

chrome.tabs.onRemoved.addListener((tabId) => chrome.storage.session.remove(jobKey(tabId)));

// 아래 함수는 우리 사이트 화면 안에서 실행된다
function note(text, background, color) {
  const p = document.createElement("p");
  p.textContent = text;
  p.setAttribute("role", "status");
  p.style.cssText = `margin:0;padding:12px;background:${background};color:${color}`;
  document.body.prepend(p);
}

function fill(html, itemId) {
  const box = document.querySelector("#f-paste");
  if (!box) return false;
  box.value = html;
  const id = box.form.elements.item_id;
  if (id) id.value = itemId;
  setTimeout(() => box.form.querySelector("button[name=fill]").click()); // 결과를 돌려준 뒤에 화면을 넘긴다
  return true;
}

// 채운 내용에 확인할 것이 없으면 저장을 누른다. 확인할 것이 있으면 이유를 적고 사용자에게 맡긴다
function save(itemId) {
  const form = document.querySelector("form input[type=hidden][name=paste_html]")?.form;
  if (!form) {
    const box = document.querySelector("#f-paste");
    return box && !box.classList.contains("is-invalid") ? "wait" : "stopped"; // wait: 아직 채우기 전 화면
  }
  const info = document.querySelector(".alert-info");
  let reason = "";
  if (!itemId) reason = "게임 ID를 찾지 못해";
  else if (info?.querySelector(".text-danger")) reason = "읽지 못한 칸이 있어";
  else if (info?.textContent.includes("붙여넣은 이름은")) reason = "우리 사이트의 이름과 달라";
  if (reason) {
    const p = document.createElement("p");
    p.textContent = `${reason} 자동으로 저장하지 않았습니다. 확인하고 저장을 눌러 주세요.`;
    p.setAttribute("role", "status");
    p.style.cssText = "margin:0;padding:12px;background:#fff3cd;color:#664d03";
    document.body.prepend(p);
    return "stopped";
  }
  setTimeout(() => form.querySelector("button[type=submit]:not([name])").click());
  return "saved";
}
