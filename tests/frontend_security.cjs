const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('jsdom');
const root = path.resolve(__dirname, '..');
const dom = new JSDOM('<div id="chat"></div><table id="dataTable"><tbody></tbody></table>', {
  url: 'https://example.invalid', runScripts: 'outside-only'
});
const { window } = dom;
window.eval(fs.readFileSync(path.join(root, 'coap_iot/static/vendor/purify.min.js'), 'utf8'));
window.eval(fs.readFileSync(path.join(root, 'coap_iot/static/safe-dom.js'), 'utf8'));
window.marked = { parse: text => text };
const attacks = [
  '<img src=x onerror="window.pwned=true">',
  '<svg onload="window.pwned=true"><script>window.pwned=true</script></svg>',
  '<a href="javascript:alert(1)">bad link</a>',
  '<iframe srcdoc="<script>alert(1)</script>"></iframe>',
  '<p style="background:url(https://tracker.invalid)">text</p>',
];
const chat = window.document.getElementById('chat');
for (const payload of attacks) {
  window.setChatText(chat, 'you:', payload);
  assert.equal(chat.querySelectorAll('img,svg,script,iframe').length, 0);
  assert.ok(chat.textContent.includes(payload));
  window.renderBotReply(chat, payload);
  assert.equal(chat.querySelectorAll('img,svg,script,iframe,[onerror],[onload],[style]').length, 0);
  for (const a of chat.querySelectorAll('a')) assert.ok(!/^javascript:/i.test(a.getAttribute('href') || ''));
}
window.renderBotReply(chat, '<p><strong>Safe formatting</strong></p>');
assert.equal(chat.querySelector('strong').textContent, 'Safe formatting');
delete window.DOMPurify;
window.renderBotReply(chat, attacks[0]);
assert.equal(chat.querySelectorAll('img').length, 0);
assert.ok(chat.textContent.includes(attacks[0]));
const source = fs.readFileSync(path.join(root, 'coap_iot/static/script.js'), 'utf8');
const render = source.slice(source.indexOf('function renderTable('), source.indexOf('function renderPagination('));
window.eval(`let data = [{notes:${JSON.stringify(attacks[0])},plant:'<b>plant</b>'}]; let currentPage=1; const rowsPerPage=8; ${render}; renderTable();`);
const table = window.document.getElementById('dataTable');
assert.equal(table.querySelectorAll('img,b').length, 0);
assert.ok(table.textContent.includes(attacks[0]));
console.log('Frontend security checks passed: text cells, user messages, Markdown sanitizer, safe fallback');
window.close();
