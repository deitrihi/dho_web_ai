// 받은 상세 HTML을 우리 사이트의 등록 화면에 붙여넣고 '칸 채우기'까지 누르는 배경 스크립트(저장은 하지 않는다)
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

  if (url.pathname === job.path) {
    await chrome.storage.session.remove(key);
    await chrome.scripting.executeScript({ target: { tabId }, func: fill, args: [job.html, job.itemId] });
  } else if (url.pathname.startsWith("/public") && !job.askedLogin) {
    // 로그인하지 않으면 공개 화면으로 넘어간다 — 로그인하고 등록 화면으로 돌아오게 한 번만 보낸다
    await chrome.storage.session.set({ [key]: { ...job, askedLogin: true } });
    await chrome.tabs.update(tabId, { url: `${job.site}/login?next=${encodeURIComponent(job.path)}` });
  }
});

chrome.tabs.onRemoved.addListener((tabId) => chrome.storage.session.remove(jobKey(tabId)));

// 우리 사이트 화면 안에서 실행된다
function fill(html, itemId) {
  const box = document.querySelector("#f-paste");
  if (!box) {
    const note = document.createElement("p");
    note.textContent = "이 화면에는 HTML을 붙여넣는 칸이 없어 채우지 못했습니다.";
    note.style.cssText = "margin:0;padding:12px;background:#fff3cd;color:#664d03";
    document.body.prepend(note);
    return;
  }
  box.value = html;
  const id = box.form.elements.item_id;
  if (id) id.value = itemId;
  box.form.querySelector("button[name=fill]").click();
}
