// This console executes only same-origin /api/v1 routes from the checked-in OpenAPI file.
// Drafts/results live in this page's memory; customer data is not persisted in browser storage.
const $ = (id) => document.getElementById(id);
const methods = new Set(['get', 'post', 'put', 'patch', 'delete']);
const drafts = new Map();
const results = new Map();
let spec, operations = [], selected, activeRequest;
$('origin').textContent = window.location.origin;

function resolve(schema) {
  if (!schema?.$ref) return schema || {};
  const prefix = '#/components/schemas/';
  if (!schema.$ref.startsWith(prefix)) throw new Error('로컬 스키마 참조만 지원합니다.');
  return spec.components.schemas[schema.$ref.slice(prefix.length)];
}
function example(schema) {
  const s = resolve(schema);
  if (s.example !== undefined) return s.example;
  if (s.default !== undefined) return s.default;
  if (s.enum) return s.enum[0];
  if (s.type === 'object') return Object.fromEntries(Object.entries(s.properties || {}).map(([k,v]) => [k, example(v)]));
  if (s.type === 'array') return [example(s.items)];
  if (s.type === 'boolean') return false;
  if (s.type === 'number' || s.type === 'integer') return s.minimum ?? 0;
  return s.format === 'uuid' ? '00000000-0000-4000-8000-000000000001' : '';
}
function defaultDraft(op) {
  const content = op.requestBody?.content?.['application/json'];
  return {
    parameters: Object.fromEntries(op.parameters.map(p => [p.name, String(p.example ?? example(p.schema))])),
    body: content ? JSON.stringify(content.example ?? example(content.schema), null, 2) : ''
  };
}
function saveDraft() {
  if (!selected) return;
  drafts.set(selected.operationId, {
    parameters: Object.fromEntries([...$('parameters').querySelectorAll('input')].map(input => [input.dataset.name, input.value])),
    body: $('body').value
  });
}
function badge(method) {
  const span = document.createElement('span');
  span.className = `method ${method}`;
  span.textContent = method.toUpperCase();
  return span;
}
function renderList() {
  const query = $('search').value.toLowerCase().trim();
  const filtered = operations.filter(op => `${op.summary} ${op.path} ${op.tags.join(' ')} ${op.method}`.toLowerCase().includes(query));
  $('count').textContent = `${filtered.length} / ${operations.length}`;
  $('operations').replaceChildren();
  const groups = [...new Set(filtered.map(op => op.tags[0] || '기타'))];
  for (const group of groups) {
    const heading = document.createElement('p'); heading.className = 'group-title'; heading.textContent = group;
    $('operations').append(heading);
    for (const op of filtered.filter(item => (item.tags[0] || '기타') === group)) {
      const button = document.createElement('button'); button.className = 'api-item'; button.type = 'button';
      button.setAttribute('aria-current', String(op === selected));
      const title = document.createElement('span'); title.className = 'item-title';
      title.append(badge(op.method), document.createTextNode(op.summary));
      const path = document.createElement('code'); path.textContent = op.path;
      button.append(title, path); button.addEventListener('click', () => select(op));
      $('operations').append(button);
    }
  }
  if (!filtered.length) $('operations').textContent = '검색 결과가 없습니다.';
}
function renderResult(result) {
  $('response-meta').replaceChildren();
  if (!result) {
    const span = document.createElement('span'); span.className = 'idle'; span.textContent = '대기 중';
    $('response-meta').append(span); $('output').textContent = 'API를 실행하면 이곳에 응답이 표시됩니다.';
    $('headers').textContent = '—'; return;
  }
  const status = document.createElement('span'); status.className = `status${result.ok ? '' : ' error'}`;
  status.textContent = result.status;
  const timing = document.createElement('span'); timing.className = 'timing'; timing.textContent = `${result.ms} ms`;
  $('response-meta').append(status, timing);
  $('output').textContent = result.text;
  $('headers').textContent = result.headers || '—';
}
function select(op) {
  saveDraft();
  if (activeRequest) { activeRequest.abort(); activeRequest = null; }
  selected = op;
  const draft = drafts.get(op.operationId) || defaultDraft(op);
  $('method').replaceWith(Object.assign(badge(op.method), {id:'method'}));
  $('path').textContent = op.path; $('summary').textContent = op.summary;
  $('description').textContent = op.description || '';
  $('write-notice').hidden = !op['x-writes-data'];
  $('parameters').replaceChildren();
  op.parameters.forEach((p, index) => {
    const wrapper = document.createElement('div'); wrapper.className = 'param';
    const label = document.createElement('label'); label.className = 'field-label'; label.htmlFor = `param-${index}`;
    label.textContent = p.name;
    const note = document.createElement('span'); note.textContent = `${p.in} · ${p.description || ''}`;
    label.append(note);
    const input = document.createElement('input'); input.id = label.htmlFor;
    input.type = 'text'; input.dataset.name = p.name; input.value = draft.parameters[p.name] ?? '';
    input.required = p.required === true; input.autocomplete = 'off'; input.spellcheck = false;
    wrapper.append(label,input); $('parameters').append(wrapper);
  });
  const content = op.requestBody?.content?.['application/json'];
  $('body-section').hidden = !content;
  $('body').value = draft.body;
  $('no-input').hidden = Boolean(content || op.parameters.length);
  const contract = {parameters: op.parameters};
  if (content) contract.requestBody = resolve(content.schema);
  contract.responses = Object.fromEntries(Object.entries(op.responses).map(([code, value]) => [code, {
    description: value.description,
    schema: resolve(Object.values(value.content || {})[0]?.schema)
  }]));
  $('contract').textContent = JSON.stringify(contract, null, 2);
  $('feedback').textContent = ''; $('send').disabled = false; $('send').textContent = 'API 실행 →';
  renderResult(results.get(op.operationId)); renderList();
  $('operation').hidden = false; $('loading').hidden = true;
}
function requestConfig() {
  saveDraft();
  const draft = drafts.get(selected.operationId);
  let path = selected.path;
  const query = new URLSearchParams();
  for (const p of selected.parameters) {
    const value = draft.parameters[p.name];
    if (p.required && !value.trim()) throw new Error(`${p.name} 값을 입력하세요.`);
    if (p.in === 'path') path = path.replaceAll(`{${p.name}}`, encodeURIComponent(value));
    if (p.in === 'query' && value) query.set(p.name, value);
  }
  if (path.includes('{')) throw new Error('경로 입력값이 누락되었습니다.');
  const url = new URL(path, location.origin);
  if (url.origin !== location.origin || !url.pathname.startsWith('/api/v1/')) throw new Error('이 서버의 /api/v1/ API만 호출할 수 있습니다.');
  url.search = query.toString();
  const headers = {Accept:'application/json, application/problem+json'};
  let body;
  if (selected.requestBody) {
    try { body = JSON.stringify(JSON.parse(draft.body)); }
    catch { throw new Error('Request body가 올바른 JSON이 아닙니다. 괄호와 따옴표를 확인하세요.'); }
    headers['Content-Type'] = 'application/json';
  }
  return {url, options:{method:selected.method.toUpperCase(), headers, ...(body !== undefined ? {body} : {})}};
}
// Keep related examples in sync, using only IDs/version returned by successful API calls.
function updateRelatedExamples(op, data, sent) {
  function update(id, mutate) {
    const target = operations.find(o => o.operationId === id);
    if (!target) return;
    const draft = drafts.get(id) || defaultDraft(target);
    mutate(draft); drafts.set(id, draft);
  }
  if (op.operationId === 'createChannelRequest' && typeof data?.id === 'string')
    update('getChannelRequest', draft => { draft.parameters.id = data.id; });
  if (op.operationId === 'createConsent' && typeof data?.id === 'string')
    update('getConsent', draft => { draft.parameters.id = data.id; });
  if (op.operationId === 'getTerms' && typeof data?.version === 'string') {
    update('createConsent', draft => {
      let body; try { body = JSON.parse(draft.body); } catch { return; }
      if (!body || typeof body !== 'object' || Array.isArray(body)) return;
      body.version = data.version;
      draft.body = JSON.stringify(body, null, 2);
      draft.parameters.termsNo = sent.parameters.termsNo;
    });
  }
}
$('request-form').addEventListener('submit', async event => {
  event.preventDefault();
  if (activeRequest) return;
  let config;
  try { config = requestConfig(); } catch (error) { $('feedback').textContent = error.message; return; }
  const op = selected, sent = structuredClone(drafts.get(op.operationId));
  const controller = new AbortController(); activeRequest = controller;
  const timeout = setTimeout(() => controller.abort(), 15000);
  const start = performance.now();
  $('send').disabled = true; $('send').textContent = '호출 중…'; $('feedback').textContent = '';
  try {
    const response = await fetch(config.url, {...config.options, signal:controller.signal, cache:'no-store', credentials:'same-origin'});
    const raw = await response.text();
    let parsed, text = raw || '(응답 본문 없음)';
    try { parsed = JSON.parse(raw); text = JSON.stringify(parsed, null, 2); } catch { /* Non-JSON errors are displayed verbatim as text. */ }
    const result = {ok:response.ok, status:`${response.status} ${response.statusText}`.trim(),
      ms:Math.round(performance.now() - start), text,
      headers:[...response.headers].map(([k,v]) => `${k}: ${v}`).join('\n')};
    results.set(op.operationId, result);
    if (response.ok) updateRelatedExamples(op, parsed, sent);
    if (selected === op) {
      renderResult(result);
      $('feedback').textContent = response.ok ? '호출 완료' : '오류 응답을 확인하세요.';
      if (response.ok && ['createChannelRequest','createConsent'].includes(op.operationId))
        $('feedback').textContent = '저장 완료 · 조회 API의 ID를 자동 입력했습니다.';
    }
  } catch (error) {
    if (activeRequest !== controller) return;
    const result = {ok:false, status:'연결 오류', ms:Math.round(performance.now()-start),
      text:error.name === 'AbortError' ? '15초 안에 응답이 없어 브라우저 대기를 종료했습니다. 서버 처리는 계속될 수 있으니 저장 API를 다시 실행하기 전에 결과를 확인하세요.' : `서버에 연결할 수 없습니다. ${error.message}`};
    results.set(op.operationId,result); renderResult(result);
  } finally {
    clearTimeout(timeout);
    if (activeRequest === controller) {
      activeRequest = null; $('send').disabled = false; $('send').textContent = 'API 실행 →';
    }
  }
});
$('reset').addEventListener('click', () => {
  const op = selected;
  // select() saves current values first, so replace the draft after that save.
  saveDraft(); drafts.set(op.operationId, defaultDraft(op)); selected = null; select(op);
});
$('copy').addEventListener('click', async () => {
  try {
    const {url, options} = requestConfig();
    const quote = value => `'${String(value).replaceAll("'", "'\\''")}'`;
    const parts = ['curl', '-X', options.method, quote(url.href)];
    for (const [key,value] of Object.entries(options.headers)) parts.push('-H', quote(`${key}: ${value}`));
    if (options.body !== undefined) parts.push('--data-raw', quote(options.body));
    await navigator.clipboard.writeText(parts.join(' ')); $('feedback').textContent = 'cURL을 복사했습니다.';
  } catch (error) { $('feedback').textContent = `복사 실패: ${error.message}`; }
});
$('search').addEventListener('input', renderList);
try {
  const response = await fetch('/api-console/openapi.json', {cache:'no-store'});
  if (!response.ok) throw new Error(`OpenAPI 명세 조회 실패 (${response.status})`);
  spec = await response.json();
  for (const [path, item] of Object.entries(spec.paths)) {
    if (!path.startsWith('/api/v1/') || path.startsWith('//') || /[?#]/.test(path)) throw new Error('지원하지 않는 API 경로입니다.');
    for (const [method, definition] of Object.entries(item)) {
      if (!methods.has(method)) continue;
      operations.push({...definition, path, method, tags:definition.tags || [], parameters:[...(item.parameters || []), ...(definition.parameters || [])]});
    }
  }
  if (!operations.length) throw new Error('등록된 API가 없습니다.');
  select(operations[0]);
} catch (error) { $('loading').textContent = `화면을 준비하지 못했습니다. ${error.message}`; }
