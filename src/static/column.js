let column = null;
let columnText = null;
let columnNote = null;
let corrections = null;
let correctionList = null;

const paperListener = (event) => {
  const edition = event.detail;

  // Cancel any pending delayed fetch from the previous paper
  if (timerId !== null) {
    clearTimeout(timerId);
    timerId = null;
  }

  // Increment generation so stale responses are ignored
  generation++;
  const currentGeneration = generation;

  // Hide column, column-note and corrections
  if (column) column.hidden = true;
  if (columnNote) columnNote.hidden = true;
  if (corrections) corrections.hidden = true;

  // When edition.complete is false, stop here
  if (!edition.complete) {
    return;
  }

  // Show column with "The columnist is still writing." in column-text
  if (column) {
    column.hidden = false;
    if (columnText) columnText.textContent = 'The columnist is still writing.';
  }

  // Wait 800 milliseconds, then fetch /api/column?day=<edition.day>
  timerId = setTimeout(async () => {
    timerId = null;
    try {
      const response = await fetch(`/api/column?day=${edition.day}`);

      // When another paper has arrived since, ignore it
      if (generation !== currentGeneration) {
        return;
      }

      // When it is not ok, hide column
      if (!response.ok) {
        if (column) column.hidden = true;
        return;
      }

      const data = await response.json();

      // Check again after parsing JSON
      if (generation !== currentGeneration) {
        return;
      }

      // sentences joined with spaces; show column-note
      if (columnText) columnText.textContent = data.sentences.join(' ');
      if (columnNote) columnNote.hidden = false;

      // struck not empty: show corrections and fill correction-list anew
      if (data.struck && data.struck.length > 0) {
        if (corrections) corrections.hidden = false;
        if (correctionList) {
          correctionList.innerHTML = '';
          for (const entry of data.struck) {
            const p = document.createElement('p');
            p.setAttribute('data-testid', 'correction');
            p.textContent = "Our columnist wrote: \u201c" + entry.text + "\u201d " + entry.reason;
            correctionList.appendChild(p);
          }
        }
      }
    } catch (error) {
      // When it fails, hide column
      if (generation === currentGeneration) {
        if (column) column.hidden = true;
      }
    }
  }, 800);
};

let columnController = null;
let timerId = null;
let generation = 0;

const init = () => {
  column = document.querySelector('[data-testid="column"]');
  columnText = document.querySelector('[data-testid="column-text"]');
  columnNote = document.querySelector('[data-testid="column-note"]');
  corrections = document.querySelector('[data-testid="corrections"]');
  correctionList = document.querySelector('[data-testid="correction-list"]');

  document.addEventListener('paper', paperListener);
};

init();