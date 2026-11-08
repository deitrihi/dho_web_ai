// Wiki.js 마크다운 편집기에서 클립보드 이미지를 붙여넣으면 문서별 에셋 폴더에 업로드하고 이미지 링크를 넣는 주입 스크립트
// Wiki.js 관리자 코드 주입은 편집기 페이지에 출력되지 않아서, NAS nginx가 /e/ 응답의 </body> 앞에
// <script src=".../static/wiki_paste_image.js">를 끼워 넣는다(sub_filter, plan-wiki-paste-image.md).
// 문서 보기 페이지의 댓글 입력칸에도 동작한다 — 보기 페이지엔 install_wiki_refine.py가 관리자 코드 주입(Body)으로
// 이 스크립트를 넣는다(plan-comment-paste-image.md).
(function () {
  // Wiki.js 에셋 폴더 이름 제한(editor-modal-media.vue의 disallowedFolderChars/localeSegmentRegex)
  var DISALLOWED = /[A-Z()=.!@#$%?&*+`~<>,;:\\/[\]¬{| ]/g;
  var LOCALE = /^[a-z]{2}(-[a-z]{2})?$/i;
  var folderCache = {};

  function jwt() {
    var m = document.cookie.match(/(?:^|;\s*)jwt=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : '';
  }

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

  // /e/<locale>/<path>(편집기) 또는 /<locale>/<path>(보기) → 폴더 이름 목록
  function folderSlugs() {
    var parts = decodeURIComponent(location.pathname).split('/').filter(Boolean);
    if (parts[0] === 'e') parts.shift();
    if (parts.length && LOCALE.test(parts[0])) parts.shift();
    return parts.map(function (p) {
      var s = p.toLowerCase().replace(DISALLOWED, '-');
      if (s.length < 2 || LOCALE.test(s)) s += '_';
      return s;
    });
  }

  function findFolder(parentId, slug) {
    return gql('query($p:Int!){assets{folders(parentFolderId:$p){id slug}}}', { p: parentId })
      .then(function (d) {
        var f = d.assets.folders.filter(function (x) { return x.slug === slug; })[0];
        return f ? f.id : null;
      });
  }

  function ensureFolder(parentId, slug) {
    var key = parentId + '/' + slug;
    if (folderCache[key]) return Promise.resolve(folderCache[key]);
    return findFolder(parentId, slug).then(function (id) {
      if (id) return id;
      return gql('mutation($p:Int!,$s:String!){assets{createFolder(parentFolderId:$p,slug:$s){responseResult{succeeded message}}}}',
        { p: parentId, s: slug })
        .then(function (d) {
          var r = d.assets.createFolder.responseResult;
          if (!r.succeeded) throw new Error(r.message);
          return findFolder(parentId, slug);
        });
    }).then(function (id) {
      if (!id) throw new Error('에셋 폴더를 만들지 못했어요: ' + slug);
      folderCache[key] = id;
      return id;
    });
  }

  function ensureFolderPath(slugs) {
    return slugs.reduce(function (prev, slug) {
      return prev.then(function (parentId) { return ensureFolder(parentId, slug); });
    }, Promise.resolve(0));
  }

  function upload(folderId, file, name) {
    // 편집기 미디어 창(FilePond)과 같은 형식 — 같은 필드 이름에 메타 JSON과 파일을 차례로 넣는다.
    var form = new FormData();
    form.append('mediaUpload', JSON.stringify({ folderId: folderId }));
    form.append('mediaUpload', file, name);
    return fetch('/u', { method: 'POST', headers: { Authorization: 'Bearer ' + jwt() }, body: form })
      .then(function (r) {
        if (r.ok) return;
        return r.json().catch(function () { return {}; }).then(function (d) {
          throw new Error(d.message || ('업로드 실패 (' + r.status + ')'));
        });
      });
  }

  function fileName(type) {
    var ext = (type.split('/')[1] || 'png').replace('jpeg', 'jpg').replace(/\+.*/, '');
    var d = new Date();
    function p(n, w) { return String(n).padStart(w || 2, '0'); }
    return 'paste-' + d.getFullYear() + p(d.getMonth() + 1) + p(d.getDate()) + '-' +
      p(d.getHours()) + p(d.getMinutes()) + p(d.getSeconds()) + '-' + p(d.getMilliseconds(), 3) + '.' + ext;
  }

  // 업로드 중에 사용자가 계속 타이핑해도 맞는 위치를 바꾸도록 자리 표시 문자열을 찾아서 교체한다.
  function replacePlaceholder(cm, placeholder, text) {
    var idx = cm.getValue().indexOf(placeholder);
    if (idx === -1) return;
    cm.replaceRange(text, cm.posFromIndex(idx), cm.posFromIndex(idx + placeholder.length));
  }

  function onPaste(cm, ev) {
    var items = (ev.clipboardData && ev.clipboardData.items) || [];
    var file = null;
    for (var i = 0; i < items.length; i++) {
      if (items[i].kind === 'file' && items[i].type.indexOf('image/') === 0) { file = items[i].getAsFile(); break; }
    }
    if (!file) return;
    ev.preventDefault();
    var slugs = folderSlugs();
    var name = fileName(file.type);
    var placeholder = '![업로드 중: ' + name + ']()';
    cm.replaceSelection(placeholder);
    ensureFolderPath(slugs)
      .then(function (folderId) { return upload(folderId, file, name); })
      .then(function () {
        replacePlaceholder(cm, placeholder, '![' + name + '](/' + slugs.concat(name).join('/') + ')');
      })
      .catch(function (e) {
        replacePlaceholder(cm, placeholder, '');
        alert('이미지 붙여넣기에 실패했어요: ' + e.message);
      });
  }

  function imageFromClipboard(ev) {
    var items = (ev.clipboardData && ev.clipboardData.items) || [];
    for (var i = 0; i < items.length; i++) {
      if (items[i].kind === 'file' && items[i].type.indexOf('image/') === 0) return items[i].getAsFile();
    }
    return null;
  }

  // 댓글 입력칸(Vuetify v-textarea, v-model) — 값을 바꾼 뒤 input 이벤트를 보내야 Vue에 반영된다.
  function setTextarea(ta, value) {
    ta.value = value;
    ta.dispatchEvent(new Event('input', { bubbles: true }));
  }

  function onCommentPaste(ev) {
    var ta = ev.target;
    if (!ta || ta.tagName !== 'TEXTAREA' || !ta.closest('.comments-main')) return;
    var file = imageFromClipboard(ev);
    if (!file) return;
    ev.preventDefault();
    var slugs = folderSlugs();
    var name = fileName(file.type);
    var placeholder = '![업로드 중: ' + name + ']()';
    setTextarea(ta, ta.value.slice(0, ta.selectionStart) + placeholder + ta.value.slice(ta.selectionEnd));
    function swap(text) {
      var idx = ta.value.indexOf(placeholder);
      if (idx !== -1) setTextarea(ta, ta.value.slice(0, idx) + text + ta.value.slice(idx + placeholder.length));
    }
    ensureFolderPath(slugs)
      .then(function (folderId) { return upload(folderId, file, name); })
      .then(function () {
        // 위키 댓글은 webapp 항목 페이지에도 표시되므로 절대 주소로 넣는다(상대 주소면 webapp에서 깨짐).
        swap('![' + name + '](' + location.origin + '/' + slugs.concat(name).join('/') + ')');
      })
      .catch(function (e) {
        swap('');
        alert('이미지 붙여넣기에 실패했어요: ' + e.message);
      });
  }
  document.addEventListener('paste', onCommentPaste, true);

  // 편집기는 Vue가 그린 뒤에 생기고(편집기 종류 선택 후 생기기도 함) 다시 만들어질 수 있어서 계속 살핀다.
  setInterval(function () {
    var el = document.querySelector('.CodeMirror');
    var cm = el && el.CodeMirror;
    if (cm && !cm._dhoPasteImage) {
      cm._dhoPasteImage = true;
      cm.on('paste', onPaste);
    }
  }, 1000);
})();
