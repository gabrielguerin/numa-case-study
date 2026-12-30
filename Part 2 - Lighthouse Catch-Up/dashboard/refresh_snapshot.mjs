// Build the browser-readable snapshot from files produced by the existing CLI.
// This is an optional offline build step. The dashboard itself requires only a browser.
import { readFileSync, writeFileSync } from 'node:fs';

const read = (path) => readFileSync(new URL(path, import.meta.url), 'utf8');
const json = (path) => JSON.parse(read(path));
const audit = json('../output/audit.json');
const repeat = json('../output/rerun/audit.json');

// Keep the full original and recovered listings, plus the actual verification results.
const snapshot = {
  original: json('../data/lighthouse/board.json'),
  recovered: json('../output/board.json'),
  audit,
  repeat: {
    input_events: repeat.input_events,
    counts: repeat.counts,
    skip_reasons: repeat.skip_reasons,
    status_changes: repeat.status_changes,
    outstanding_reviews: repeat.outstanding_reviews,
    board_identical: read('../output/board.json') === read('../output/rerun/board.json'),
    handover_identical: read('../output/handover.md') === read('../output/rerun/handover.md'),
  },
  handover: read('../output/handover.md'),
  health: json('../output/health.json'),
};

// A script file can be read from file:// without an HTTP server or fetch requests.
writeFileSync(
  new URL('./snapshot.js', import.meta.url),
  `// Generated from the fictional case-study input and CLI outputs.\nwindow.lighthouseSnapshot = ${JSON.stringify(snapshot, null, 2)};\n`,
);
console.log('Updated dashboard/snapshot.js');
