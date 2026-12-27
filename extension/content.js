// ssjoy 목록과 상세 화면에 '보내기' 버튼을 넣고, 누른 항목의 상세 HTML을 배경 스크립트로 넘기는 스크립트
(() => {
  const read = document.querySelector("div.dhoinfoRead");
  const AUTO = "#dho-send"; // 목록의 버튼으로 연 상세 화면이라는 표시

  if (!read) {
    // 목록에는 상세 내용이 없어, 버튼은 그 항목의 상세 화면을 새 탭으로 연다. 보내기는 거기서 이어진다
    for (const name of document.querySelectorAll("div.dhoinfoList td.infoName > a[href]")) {
      const url = new URL(name.href);
      if (!/^\/dho\/[a-zA-Z]+\/\d+$/.test(url.pathname)) continue;
      const link = document.createElement("a");
      link.href = url.origin + url.pathname + AUTO;
      link.target = "_blank";
      link.rel = "noopener";
      link.textContent = "보내기";
      link.title = `${name.textContent.trim()} — DHO 아카이브로 보내기`;
      link.style.cssText = "margin-left:6px;padding:1px 6px;border-radius:3px;background:#446e9b;color:#fff;font-size:11px;text-decoration:none";
      name.parentElement.append(link);
    }
    return;
  }

  // 카테고리와 게임 ID — 주소에서 읽고, 없으면 '수정'·'목록' 링크에서 찾는다
  function identify() {
    const url = new URL(location.href);
    const path = url.pathname.match(/^\/dho\/(?:([a-zA-Z]+)\/)?(\d+)\/?$/);
    const edit = [...read.querySelectorAll(".readFooter a[href]")]
      .map((a) => new URL(a.href).searchParams).find((q) => q.get("document_srl"));
    const list = [...read.querySelectorAll(".readFooter a[href]")]
      .map((a) => new URL(a.href).pathname.match(/^\/dho\/([a-zA-Z]+)$/)).find(Boolean);
    return {
      category: path?.[1] || url.searchParams.get("mid") || edit?.get("mid") || list?.[1] || null,
      itemId: path?.[2] || url.searchParams.get("document_srl") || edit?.get("document_srl") || "",
    };
  }

  const bar = document.createElement("div");
  bar.style.cssText = "margin:0 0 8px;font-size:13px";
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "DHO 아카이브로 보내기";
  button.style.cssText = "padding:6px 12px;border:0;border-radius:4px;background:#446e9b;color:#fff;font-size:13px;cursor:pointer";
  const message = document.createElement("span");
  message.style.cssText = "margin-left:8px";
  message.setAttribute("role", "status");
  bar.append(button, message);
  read.before(bar); // 상세 HTML 바깥이라 보내는 내용에 섞이지 않는다

  async function send(sameTab) {
    const { category, itemId } = identify();
    if (!category) {
      message.textContent = "카테고리를 찾지 못했습니다.";
      return;
    }
    button.disabled = true;
    try {
      const { error } = await chrome.runtime.sendMessage({ category, itemId, html: read.outerHTML, sameTab });
      message.textContent = error || "새 탭에서 열었습니다.";
    } catch {
      message.textContent = "확장 프로그램이 바뀌었습니다. 이 화면을 새로고침해 주세요.";
    }
    button.disabled = false;
  }
  button.addEventListener("click", () => send(false));

  if (location.hash === AUTO) {
    history.replaceState(history.state, "", location.pathname + location.search); // 뒤로 오거나 새로고침해도 다시 보내지 않게
    send(true);
  }
})();
