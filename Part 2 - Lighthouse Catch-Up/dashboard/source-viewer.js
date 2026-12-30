/* An offline, line-addressable viewer for exact captured local files. */
(() => {
  const files = window.lighthouseTrace?.sources || {};
  const parameters = new URLSearchParams(location.search);
  const file = parameters.get('file') || 'src/lighthouse.py';
  const byId = (id) => document.getElementById(id);
  if (!Object.hasOwn(files, file)) {
    byId('source-error').hidden = false;
    return;
  }

  const lines = files[file].split(/\r?\n/);
  const dropdown = byId('source-file');
  for (const path of Object.keys(files)) {
    const option = document.createElement('option');
    option.value = path;
    option.textContent = path;
    dropdown.append(option);
  }
  dropdown.value = file;
  dropdown.addEventListener('change', () => {
    location.href = `source.html?file=${encodeURIComponent(dropdown.value)}#L1`;
  });
  byId('source-title').textContent = file;
  document.title = `${file} · Lighthouse source`;
  byId('raw-file').href = `../${file}`;
  byId('line-number').max = lines.length;

  const fragment = document.createDocumentFragment();
  for (const [index, text] of lines.entries()) {
    const number = index + 1;
    const row = document.createElement('div');
    row.className = 'source-line';
    row.id = `L${number}`;
    const anchor = document.createElement('a');
    anchor.href = `#L${number}`;
    anchor.className = 'source-line-number';
    anchor.textContent = number;
    anchor.tabIndex = -1;
    anchor.setAttribute('aria-label', `Line ${number}`);
    const code = document.createElement('code');
    code.textContent = text || ' ';
    row.append(anchor, code);
    fragment.append(row);
  }
  byId('source-lines').append(fragment);

  function showLine() {
    const requested = Number(/^#L(\d+)$/.exec(location.hash)?.[1]) || 1;
    const number = Math.max(1, Math.min(lines.length, requested));
    const selected = byId(`L${number}`);
    document.querySelector('.source-line.selected')?.classList.remove('selected');
    selected.classList.add('selected');
    byId('line-number').value = number;
    byId('editor-location').textContent = `${file}:${number}`;
    // Scroll the code region, keeping the file selector and editor location visible.
    const region = byId('source-lines');
    const offset = selected.getBoundingClientRect().top - region.getBoundingClientRect().top + region.scrollTop;
    region.scrollTop = Math.max(0, offset - (region.clientHeight - selected.clientHeight) / 2);
  }
  byId('line-form').addEventListener('submit', (event) => {
    event.preventDefault();
    const line = Number(byId('line-number').value);
    if (line >= 1 && line <= lines.length) {
      if (location.hash === `#L${line}`) showLine();
      else location.hash = `L${line}`;
    }
  });
  window.addEventListener('hashchange', showLine);
  requestAnimationFrame(showLine);
})();
