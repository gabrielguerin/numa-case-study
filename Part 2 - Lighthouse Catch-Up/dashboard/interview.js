/* Render the interview documentation from the same generated source and line map as the Markdown guide. */
(() => {
  const trace = window.lighthouseTrace;
  if (!trace) return;

  function node(tag, className = '', text) {
    const result = document.createElement(tag);
    if (className) result.className = className;
    if (text !== undefined) result.textContent = text;
    return result;
  }

  function sourceLink(file, line, text) {
    const link = node('a', 'text-blue-700 hover:underline font-medium', text);
    link.href = `source.html?file=${encodeURIComponent(file)}#L${line}`;
    link.target = '_blank';
    link.rel = 'noopener';
    return link;
  }

  function showTrace(details) {
    const section = trace.sections[details.dataset.trace];
    const content = details.querySelector('.trace-body');
    content.append(node('p', 'trace-purpose', section.purpose), node('h3', '', 'Files used'));
    const files = node('ul', 'trace-files');
    for (const item of section.files) {
      const row = node('li');
      row.append(sourceLink(item.path, 1, item.path), node('span', 'trace-file-purpose', item.purpose));
      files.append(row);
    }
    content.append(files, node('h3', '', 'Relevant Python code'));
    section.snippets.forEach((snippet, index) => {
      const block = node('details', 'trace-code');
      block.open = index === 0;
      block.append(node('summary', '', snippet.title));
      const header = node('div', 'trace-code-header');
      header.append(sourceLink(snippet.file, snippet.start, `${snippet.file}:${snippet.start}–${snippet.end}`));
      const pre = node('pre', 'code-block');
      const text = trace.sources[snippet.file].split(/\r?\n/).slice(snippet.start - 1, snippet.end).join('\n');
      pre.append(node('code', 'language-python', text));
      block.append(header, pre);
      content.append(block);
    });
    const tests = node('ul', 'trace-tests');
    for (const test of section.tests) {
      const item = node('li');
      item.append(sourceLink(test.file, test.start, test.title), node('span', 'trace-file-purpose', `${test.file}:${test.start}`));
      tests.append(item);
    }
    content.append(node('h3', '', 'Relevant tests'), tests);
  }

  // Copying is optional. If the browser restricts clipboard access from a local file,
  // select the command text so it can still be copied using the keyboard.
  async function copyCommands(pre, button) {
    try {
      await navigator.clipboard.writeText(pre.textContent);
      button.textContent = 'Copied';
    } catch {
      const selection = window.getSelection();
      const range = document.createRange();
      range.selectNodeContents(pre);
      selection.removeAllRanges();
      selection.addRange(range);
      button.textContent = 'Selected';
    }
    setTimeout(() => { button.textContent = 'Copy commands'; }, 1800);
  }

  for (const details of document.querySelectorAll('[data-trace]')) showTrace(details);
  const guide = document.getElementById('testing-content');
  trace.steps.forEach((step, index) => {
    const card = node('article', 'test-step');
    const heading = node('div', 'test-step-heading');
    heading.append(node('h3', '', `${index + 1}. ${step.title}`));
    const copy = node('button', 'secondary-button rounded-lg text-sm font-medium', 'Copy commands');
    copy.type = 'button';
    copy.setAttribute('aria-label', `Copy commands for step ${index + 1}`);
    heading.append(copy);
    const pre = node('pre', 'code-block');
    pre.append(node('code', 'language-bash', step.commands));
    copy.addEventListener('click', () => copyCommands(pre, copy));
    const expected = node('p', 'expected-result');
    expected.append(node('strong', '', 'Expected result. '), document.createTextNode(step.expected));
    card.append(heading, pre, expected);
    guide.append(card);
  });
})();
