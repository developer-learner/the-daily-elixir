const getEl = (id) => document.querySelector(`[data-testid="${id}"]`);

let currentEdition = null;
let isSubmitting = false;

function renderFarewells(farewells) {
  const container = getEl('farewell-list');
  if (!container) return;
  
  container.textContent = '';
  
  if (!Array.isArray(farewells) || farewells.length === 0) {
    const wrapper = getEl('farewells');
    if (wrapper) wrapper.hidden = true;
    return;
  }
  
  const wrapper = getEl('farewells');
  if (wrapper) wrapper.hidden = false;
  
  farewells.forEach((entry) => {
    const div = document.createElement('div');
    div.setAttribute('data-testid', 'farewell');
    
    const nameP = document.createElement('p');
    nameP.className = 'name';
    nameP.textContent = entry.name;
    div.appendChild(nameP);
    
    const textP = document.createElement('p');
    textP.textContent = entry.text;
    div.appendChild(textP);
    
    if (entry.last_words != null) {
      const lastP = document.createElement('p');
      lastP.className = 'last';
      lastP.setAttribute('data-testid', 'last-words');
      lastP.textContent = 'Its last words: ' + entry.last_words;
      div.appendChild(lastP);
    }
    
    container.appendChild(div);
  });
}

function renderMissing(edition) {
  const missingArea = getEl('missing');
  const missingAnswers = getEl('missing-answers');
  const missingReply = getEl('missing-reply');
  const takeBack = getEl('take-back');

  if (!edition || !edition.missing) {
    if (missingArea) missingArea.hidden = true;
    return;
  }

  if (missingArea) missingArea.hidden = false;

  const answer = edition.missing.answer;

  if (answer === null) {
    if (missingAnswers) missingAnswers.hidden = false;
    if (missingReply) missingReply.hidden = true;
    if (takeBack) takeBack.hidden = true;
  } else if (answer === 'rest' || answer === 'search') {
    if (missingAnswers) missingAnswers.hidden = true;
    if (takeBack) takeBack.hidden = false;
    if (missingReply) {
      missingReply.hidden = false;
      missingReply.textContent = answer === 'rest' 
        ? 'In the daily paper, its farewell would run tomorrow.' 
        : 'The search goes on. We will ask again in two weeks.';
    }
  }
}

function updateNotice() {
  const letRest = getEl('let-rest');
  const keepLooking = getEl('keep-looking');
  const takeBack = getEl('take-back');

  renderMissing(currentEdition);
  
  if (letRest) letRest.disabled = isSubmitting;
  if (keepLooking) keepLooking.disabled = isSubmitting;
  if (takeBack) takeBack.disabled = isSubmitting;
}

async function sendAnswer(answer, editionAtStart) {
  if (isSubmitting) return;
  
  isSubmitting = true;
  updateNotice();
  
  try {
    const response = await fetch('/api/answers', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        project: currentEdition.missing.project,
        answer: answer
      })
    });
    
    if (!response.ok) {
      let detail = null;
      try {
        const data = await response.json();
        if (data && typeof data.detail === 'string') {
          detail = data.detail;
        }
      } catch (e) {
        // body unreadable — use default message
      }
      if (currentEdition !== editionAtStart) {
        return;
      }
      isSubmitting = false;
      updateNotice();
      const missingReply = getEl('missing-reply');
      if (missingReply) {
        missingReply.textContent = detail || 'The answer was not saved.';
        missingReply.hidden = false;
      }
      return;
    }
    
    if (currentEdition !== editionAtStart) {
      return;
    }
    
    isSubmitting = false;
    currentEdition.missing.answer = answer;
    updateNotice();
    
    const targetId = answer === null ? 'let-rest' : 'take-back';
    const targetEl = getEl(targetId);
    if (targetEl) targetEl.focus();
    
  } catch (error) {
    if (currentEdition !== editionAtStart) {
      return;
    }
    
    isSubmitting = false;
    updateNotice();
    
    const missingReply = getEl('missing-reply');
    if (missingReply) {
      missingReply.textContent = 'The answer was not saved.';
      missingReply.hidden = false;
    }
  }
}

function handlePaperEvent(event) {
  const newEdition = event.detail;
  currentEdition = newEdition;
  isSubmitting = false;
  
  updateNotice();
  renderFarewells(newEdition.farewells);
}

document.addEventListener('paper', handlePaperEvent);

const letRestBtn = getEl('let-rest');
if (letRestBtn) {
  letRestBtn.addEventListener('click', () => {
    if (currentEdition && currentEdition.missing) {
      sendAnswer('rest', currentEdition);
    }
  });
}

const keepLookingBtn = getEl('keep-looking');
if (keepLookingBtn) {
  keepLookingBtn.addEventListener('click', () => {
    if (currentEdition && currentEdition.missing) {
      sendAnswer('search', currentEdition);
    }
  });
}

const takeBackBtn = getEl('take-back');
if (takeBackBtn) {
  takeBackBtn.addEventListener('click', () => {
    if (currentEdition && currentEdition.missing) {
      sendAnswer(null, currentEdition);
    }
  });
}