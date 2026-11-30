// All user text stays text. Only sanitized Markdown may create DOM nodes.
function setChatText(element, label, text) {
  element.replaceChildren();
  const paragraph = document.createElement('p');
  const heading = document.createElement('b');
  heading.textContent = label + ' ';
  paragraph.append(heading, document.createTextNode(String(text)));
  element.append(paragraph);
}

function renderBotReply(element, text) {
  setChatText(element, 'Gemini:', '');
  if (!window.DOMPurify || !window.marked) {
    element.append(document.createTextNode(String(text)));
    return;
  }
  const fragment = DOMPurify.sanitize(marked.parse(String(text)), {
    ALLOWED_TAGS: ['p', 'br', 'b', 'strong', 'i', 'em', 'ul', 'ol', 'li',
                   'blockquote', 'pre', 'code', 'a', 'h1', 'h2', 'h3',
                   'h4', 'hr', 'table', 'thead', 'tbody', 'tr', 'th', 'td'],
    ALLOWED_ATTR: ['href', 'title'],
    RETURN_DOM_FRAGMENT: true,
  });
  element.append(fragment);
}
