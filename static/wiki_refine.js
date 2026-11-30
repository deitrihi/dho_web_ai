// Wiki.js 보기 페이지에 "AI 다듬기" 버튼을 띄우고, 결과를 확인 후 사용자 권한으로 저장하는 주입 스크립트
// install_wiki_refine.py가 Wiki.js 관리자 설정(Body HTML 주입)에 <script src=".../static/wiki_refine.js">로
// 넣는다. API 주소는 이 스크립트를 내려준 webapp origin을 그대로 쓴다.
(function () {
  var API = new URL(document.currentScript.src).origin + '/wiki/refine';

  function jwt() {
    var m = document.cookie.match(/(?:^|;\s*)jwt=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : '';
  }

  // 같은 origin의 Wiki.js GraphQL을 사용자 JWT로 호출 — 권한 검사는 Wiki.js가 한다.
  function gql(query, variables) {
    return fetch('/graphql', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + jwt() },
      body: JSON.stringify({ query: query, variables: variables })
    }).then(function (r) { return r.json(); }).then(function (d) {
      if (d.errors && d.errors.length) throw new Error(d.errors[0].message);
      return d.data;
    });
  }

  function el(tag, style, text) {
    var e = document.createElement(tag);
    if (style) e.style.cssText = style;
    if (text) e.textContent = text;
    return e;
  }

  var BTN = 'border:0;border-radius:4px;padding:8px 16px;font-size:14px;cursor:pointer;';

  function showModal(page, original, result) {
    var overlay = el('div', 'position:fixed;inset:0;z-index:9999;background:rgba(0,0,0,.5);display:flex;align-items:center;justify-content:center;padding:16px;');
    var box = el('div', 'background:#fff;color:#222;border-radius:8px;width:100%;max-width:1200px;height:90vh;display:flex;flex-direction:column;padding:16px;gap:8px;box-sizing:border-box;');
    var note = '항목 링크 후보 ' + result.candidates + '개를 참고했어요.';
    if (result.partial) note += ' 자동 생성 부분은 그대로 두고 <!-- dho:user-content --> 아래만 다듬었어요.';
    box.appendChild(el('div', 'font-size:18px;font-weight:600;', 'AI 다듬기 결과'));
    box.appendChild(el('div', 'font-size:13px;color:#666;', note + ' 오른쪽 결과는 직접 고칠 수 있어요.'));

    var cols = el('div', 'flex:1;display:flex;gap:8px;min-height:0;flex-wrap:wrap;');
    function col(label, value, readOnly) {
      var c = el('div', 'flex:1 1 320px;display:flex;flex-direction:column;min-height:0;');
      c.appendChild(el('div', 'font-size:13px;font-weight:600;margin-bottom:4px;', label));
      var ta = el('textarea', 'flex:1;min-height:200px;width:100%;box-sizing:border-box;font:13px/1.5 monospace;padding:8px;border:1px solid #ccc;border-radius:4px;resize:none;background:' + (readOnly ? '#f6f6f6' : '#fff') + ';color:#222;');
      ta.value = value;
      ta.readOnly = readOnly;
      c.appendChild(ta);
      cols.appendChild(c);
      return ta;
    }
    col('원문', original, true);
    var refined = col('AI 결과', result.content, false);
    box.appendChild(cols);

    var actions = el('div', 'display:flex;justify-content:flex-end;gap:8px;');
    var cancel = el('button', BTN + 'background:#e0e0e0;color:#222;', '취소');
    var apply = el('button', BTN + 'background:#1976d2;color:#fff;', '적용하고 저장');
    cancel.onclick = function () { document.body.removeChild(overlay); };
    apply.onclick = function () {
      apply.disabled = cancel.disabled = true;
      apply.textContent = '저장 중...';
      // Wiki.js updatePage는 안 보낸 값을 유지하지 않고 덮어쓴다(isPublished→false, 태그/스크립트
      // 초기화) — 편집기 저장처럼 기존 값을 전부 그대로 다시 보낸다.
      gql('mutation($id:Int!,$content:String!,$description:String!,$editor:String!,$isPrivate:Boolean!,' +
        '$isPublished:Boolean!,$locale:String!,$path:String!,$publishEndDate:Date,$publishStartDate:Date,' +
        '$scriptCss:String,$scriptJs:String,$tags:[String]!,$title:String!){pages{update(id:$id,content:$content,' +
        'description:$description,editor:$editor,isPrivate:$isPrivate,isPublished:$isPublished,locale:$locale,' +
        'path:$path,publishEndDate:$publishEndDate,publishStartDate:$publishStartDate,scriptCss:$scriptCss,' +
        'scriptJs:$scriptJs,tags:$tags,title:$title){responseResult{succeeded message}}}}',
        {
          id: page.id, content: refined.value, description: page.description, editor: page.editor,
          isPrivate: page.isPrivate, isPublished: page.isPublished, locale: page.locale, path: page.path,
          publishEndDate: page.publishEndDate || '', publishStartDate: page.publishStartDate || '',
          scriptCss: page.scriptCss || '', scriptJs: page.scriptJs || '',
          tags: page.tags.map(function (t) { return t.tag; }), title: page.title
        })
        .then(function (d) {
          var r = d.pages.update.responseResult;
          if (!r.succeeded) throw new Error(r.message);
          window.location.reload();
        })
        .catch(function (e) {
          alert('저장에 실패했어요: ' + e.message);
          apply.disabled = cancel.disabled = false;
          apply.textContent = '적용하고 저장';
        });
    };
    actions.appendChild(cancel);
    actions.appendChild(apply);
    box.appendChild(actions);
    overlay.appendChild(box);
    document.body.appendChild(overlay);
  }

  function run(btn, pageId) {
    btn.disabled = true;
    btn.textContent = 'AI가 다듬는 중...';
    var page;
    gql('query($id:Int!){pages{single(id:$id){id path locale title description editor content isPrivate ' +
      'isPublished publishStartDate publishEndDate scriptCss scriptJs tags{tag}}}}', { id: pageId })
      .then(function (d) {
        page = d.pages.single;
        if (page.editor !== 'markdown') throw new Error('Markdown 문서만 다듬을 수 있어요.');
        return fetch(API, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + jwt() },
          body: JSON.stringify({ path: page.path, content: page.content })
        });
      })
      .then(function (r) {
        return r.json().catch(function () { return { error: 'AI 서버 응답 오류 (' + r.status + ')' }; });
      })
      .then(function (res) {
        if (res.error) throw new Error(res.error);
        showModal(page, page.content, res);
      })
      .catch(function (e) { alert(e.message); })
      .then(function () {
        btn.disabled = false;
        btn.textContent = 'AI 다듬기';
      });
  }

  function mount() {
    var store = window.WIKI && window.WIKI.$store;
    // 보기 페이지(.page-col-content)에서만, 쓰기 권한이 있는 사용자에게만 띄운다.
    if (!store || !document.querySelector('.page-col-content')) return false;
    var pageId = store.get('page/id');
    if (!pageId) return false;
    if (!store.get('page/effectivePermissions@pages.write')) return true;
    var btn = el('button', BTN + 'position:fixed;right:16px;bottom:88px;z-index:5;background:#7b1fa2;color:#fff;box-shadow:0 2px 6px rgba(0,0,0,.3);', 'AI 다듬기');
    btn.onclick = function () { run(btn, pageId); };
    document.body.appendChild(btn);
    return true;
  }

  var tries = 0;
  var timer = setInterval(function () {
    if (mount() || ++tries > 60) clearInterval(timer);
  }, 250);
})();
