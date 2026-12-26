const riddleSection = document.querySelector('[data-testid="riddle"]');
const riddleText = document.querySelector('[data-testid="riddle-text"]');
const riddleChoices = document.querySelector('[data-testid="riddle-choices"]');
const riddleVerdict = document.querySelector('[data-testid="riddle-verdict"]');
const riddleScore = document.querySelector('[data-testid="riddle-score"]');

let currentDay = null;

function setButtonsDisabled(disabled) {
  if (!riddleChoices) return;
  const buttons = riddleChoices.querySelectorAll('button');
  for (const btn of buttons) {
    btn.disabled = disabled;
  }
}

function clearChoiceClasses() {
  if (!riddleChoices) return;
  const buttons = riddleChoices.querySelectorAll('button');
  for (const btn of buttons) {
    btn.classList.remove('right', 'wrong');
  }
}

function renderRiddle(data, editionDay) {
  if (currentDay !== editionDay) return;

  if (riddleText) {
    riddleText.textContent = data.text;
  }

  if (riddleChoices) {
    riddleChoices.textContent = '';
    for (const choice of data.choices) {
      const button = document.createElement('button');
      button.type = 'button';
      button.setAttribute('data-testid', 'riddle-choice');
      button.textContent = choice;
      button.addEventListener('click', () => handleGuess(choice, editionDay));
      riddleChoices.appendChild(button);
    }
  }

  if (riddleVerdict) {
    riddleVerdict.textContent = '';
  }

  if (data.guess !== null) {
    applyGuessState(data);
  } else {
    setButtonsDisabled(false);
  }

  if (riddleScore) {
    if (data.asked === 0) {
      riddleScore.textContent = '';
    } else {
      riddleScore.textContent = `${data.right} of ${data.asked} right so far.`;
    }
  }

  if (riddleSection) {
    riddleSection.hidden = false;
  }
}

function applyGuessState(data) {
  if (!riddleChoices || !riddleVerdict) return;

  setButtonsDisabled(true);
  clearChoiceClasses();

  const buttons = riddleChoices.querySelectorAll('button');
  for (const btn of buttons) {
    if (btn.textContent === data.answer) {
      btn.className = 'right';
    } else if (btn.textContent === data.guess && data.guess !== data.answer) {
      btn.className = 'wrong';
    }
  }

  riddleVerdict.textContent = '';

  const prefix = data.guess === data.answer ? 'Right. ' : 'No. ';
  riddleVerdict.appendChild(document.createTextNode(prefix + 'It was ' + data.answer + ', on '));

  if (data.origin) {
    const link = document.createElement('a');
    link.setAttribute('data-testid', 'riddle-origin');
    link.href = `./?day=${data.origin.day}`;
    link.textContent = data.origin.date_text;
    riddleVerdict.appendChild(link);
  }

  riddleVerdict.appendChild(document.createTextNode('.'));

  if (riddleScore) {
    if (data.asked === 0) {
      riddleScore.textContent = '';
    } else {
      riddleScore.textContent = `${data.right} of ${data.asked} right so far.`;
    }
  }
}

async function fetchRiddle(edition) {
  const day = edition.day;
  currentDay = day;

  if (riddleSection) {
    riddleSection.hidden = true;
  }

  try {
    const response = await fetch(`/api/riddle?day=${encodeURIComponent(day)}`);
    if (!response.ok) {
      return;
    }
    const data = await response.json();
    if (currentDay !== day) return;
    renderRiddle(data, day);
  } catch (e) {
    // fetch failed or JSON parse failed — leave riddle hidden
  }
}

async function handleGuess(choice, editionDay) {
  if (currentDay !== editionDay) return;

  setButtonsDisabled(true);

  try {
    const response = await fetch('/api/guesses', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ day: editionDay, choice })
    });

    if (currentDay !== editionDay) return;

    if (!response.ok) {
      setButtonsDisabled(false);
      if (riddleVerdict) {
        riddleVerdict.textContent = 'The answer was not saved. Try again.';
      }
      return;
    }

    const data = await response.json();
    if (currentDay !== editionDay) return;
    applyGuessState(data);
  } catch (e) {
    if (currentDay !== editionDay) return;
    setButtonsDisabled(false);
    if (riddleVerdict) {
      riddleVerdict.textContent = 'The answer was not saved. Try again.';
    }
  }
}

document.addEventListener('paper', (event) => {
  const edition = event.detail;
  if (!edition) return;
  fetchRiddle(edition);
});