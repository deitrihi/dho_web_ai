// 보낼 사이트 주소를 저장하고 그 사이트의 접근 권한을 받는 설정 화면 스크립트
const input = document.querySelector("#site");
const statusText = document.querySelector("#status");

(async () => {
  const { site } = await chrome.storage.sync.get("site");
  if (site) input.value = site;
})();

document.querySelector("#form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    const text = input.value.trim();
    const url = new URL(/^https?:\/\//.test(text) ? text : `https://${text}`);
    // 권한 요청은 누른 직후에만 되므로 앞에 await를 두지 않는다
    const granted = await chrome.permissions.request({ origins: [`${url.origin}/*`] });
    if (!granted) {
      statusText.textContent = "사이트 접근을 허용해야 칸을 채울 수 있습니다.";
      return;
    }
    await chrome.storage.sync.set({ site: url.origin });
    input.value = url.origin;
    statusText.textContent = "저장했습니다.";
  } catch {
    statusText.textContent = "주소를 확인해 주세요. https://로 시작하는 주소만 쓸 수 있습니다.";
  }
});
