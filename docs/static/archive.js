const notice = document.querySelector('[data-testid="notice"]');
const archive = document.querySelector('[data-testid="archive"]');
const readout = document.querySelector('[data-testid="readout"]');
const yearsContainer = document.querySelector('[data-testid="years"]');
const recordsContainer = document.querySelector('[data-testid="records"]');
const retryButton = document.querySelector('[data-testid="retry"]');

if (!notice || !archive || !readout || !yearsContainer || !recordsContainer || !retryButton) {
  throw new Error('Missing required elements in the DOM.');
}

const DAY_NAMES = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
const MONTH_NAMES = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

function formatNumber(num) {
  return num.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

function parseDateParts(dateStr) {
  const [year, month, day] = dateStr.split('-').map(Number);
  return { year, month, day };
}

function getDayOfYear(dateStr) {
  const { year, month, day } = parseDateParts(dateStr);
  const date = Date.UTC(year, month - 1, day);
  const start = Date.UTC(year, 0, 1);
  return Math.round((date - start) / (1000 * 60 * 60 * 24));
}

function formatDateLong(dateStr) {
  const { year, month, day } = parseDateParts(dateStr);
  const d = new Date(Date.UTC(year, month - 1, day));
  const dayName = DAY_NAMES[d.getUTCDay()];
  const monthName = MONTH_NAMES[month - 1];
  return `${dayName}, ${day} ${monthName} ${year}`;
}

function renderYears(yearsData) {
  yearsContainer.textContent = '';
  
  let MOST = 0;
  for (const year of yearsData) {
    for (const day of year.days) {
      if (day.changes > MOST) {
        MOST = day.changes;
      }
    }
  }

  for (const yearData of yearsData) {
    const section = document.createElement('section');
    section.setAttribute('data-testid', 'year');
    
    const isEmpty = yearData.days.length === 0;
    section.className = isEmpty ? 'year empty' : 'year';

    const h2 = document.createElement('h2');
    h2.textContent = yearData.year.toString();
    section.appendChild(h2);

    const p = document.createElement('p');
    if (isEmpty) {
      p.textContent = 'Nobody was in town.';
    } else if (yearData.changes === 1) {
      p.textContent = 'One change';
    } else {
      p.textContent = `${formatNumber(yearData.changes)} changes`;
    }
    section.appendChild(p);

    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('data-testid', 'year-lines');
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', `The days of ${yearData.year}`);
    svg.setAttribute('preserveAspectRatio', 'none');

    let maxHeight = 30;
    if (!isEmpty) {
      maxHeight = 0;
      for (const day of yearData.days) {
        const h = 6 + 94 * Math.sqrt(day.changes / MOST);
        if (h > maxHeight) {
          maxHeight = h;
        }
      }
      maxHeight = Math.max(30, maxHeight);
    }

    svg.setAttribute('viewBox', `0 ${100 - maxHeight} 366 ${maxHeight}`);
    svg.style.setProperty('--tall', String(maxHeight / 100));

    if (!isEmpty) {
      svg.setAttribute('tabindex', '0');
      
      let chosenIndex = -1;
      const rects = [];

      for (const day of yearData.days) {
        const rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
        rect.setAttribute('data-testid', 'day');
        
        const dayOfYear = getDayOfYear(day.day);
        const h = 6 + 94 * Math.sqrt(day.changes / MOST);
        
        rect.setAttribute('x', String(dayOfYear + 0.1));
        rect.setAttribute('width', '0.8');
        rect.setAttribute('y', String(100 - h));
        rect.setAttribute('height', String(h));
        rect.setAttribute('fill', 'var(--ink)');
        
        rects.push({ element: rect, data: day });
        svg.appendChild(rect);
      }

      function chooseDay(index) {
        if (chosenIndex >= 0 && chosenIndex < rects.length) {
          rects[chosenIndex].element.setAttribute('fill', 'var(--ink)');
        }
        
        if (index >= 0 && index < rects.length) {
          chosenIndex = index;
          rects[chosenIndex].element.setAttribute('fill', 'var(--lamp)');
          
          const dayData = rects[chosenIndex].data;
          const formattedDate = formatDateLong(dayData.day);
          const changesText = dayData.changes === 1 ? 'one change' : `${formatNumber(dayData.changes)} changes`;
          readout.textContent = `${formattedDate}: ${changesText}, mostly ${dayData.project}.`;
        } else {
          chosenIndex = -1;
        }
      }

      function clearChoice() {
        if (chosenIndex >= 0 && chosenIndex < rects.length) {
          rects[chosenIndex].element.setAttribute('fill', 'var(--ink)');
          chosenIndex = -1;
        }
      }

      function openChosenDay() {
        if (chosenIndex >= 0 && chosenIndex < rects.length) {
          window.location.href = `./?day=${rects[chosenIndex].data.day}`;
        }
      }

      function chooseNearest(e) {
        const pt = svg.createSVGPoint();
        pt.x = e.clientX;
        pt.y = e.clientY;
        const svgP = pt.matrixTransform(svg.getScreenCTM().inverse());
        
        let nearestIndex = -1;
        let minDist = Infinity;
        
        for (let i = 0; i < rects.length; i++) {
          const rect = rects[i].element;
          const middle = parseFloat(rect.getAttribute('x')) + parseFloat(rect.getAttribute('width')) / 2;
          const dist = Math.abs(svgP.x - middle);
          if (dist < minDist) {
            minDist = dist;
            nearestIndex = i;
          }
        }
        
        if (nearestIndex !== -1) {
          chooseDay(nearestIndex);
        }
      }

      svg.addEventListener('pointermove', chooseNearest);

      // A tap on a touch screen has no pointer to follow, so choose the day here.
      svg.addEventListener('click', (e) => {
        chooseNearest(e);
        openChosenDay();
      });

      svg.addEventListener('keydown', (e) => {
        switch (e.key) {
          case 'ArrowRight':
            e.preventDefault();
            if (chosenIndex === -1) {
              chooseDay(0);
            } else if (chosenIndex < rects.length - 1) {
              chooseDay(chosenIndex + 1);
            }
            break;
          case 'ArrowLeft':
            e.preventDefault();
            if (chosenIndex === -1) {
              chooseDay(rects.length - 1);
            } else if (chosenIndex > 0) {
              chooseDay(chosenIndex - 1);
            }
            break;
          case 'Home':
            e.preventDefault();
            chooseDay(0);
            break;
          case 'End':
            e.preventDefault();
            chooseDay(rects.length - 1);
            break;
          case 'Enter':
            e.preventDefault();
            openChosenDay();
            break;
        }
      });

      svg.addEventListener('pointerleave', () => {
        clearChoice();
      });

      svg.addEventListener('blur', () => {
        clearChoice();
      });
    }

    section.appendChild(svg);
    yearsContainer.appendChild(section);
  }
}

function renderRecords(recordsData) {
  recordsContainer.textContent = '';
  
  for (const record of recordsData) {
    const article = document.createElement('article');
    article.setAttribute('data-testid', 'record');
    article.className = 'record';

    const h3 = document.createElement('h3');
    h3.textContent = record.title;
    article.appendChild(h3);

    const p = document.createElement('p');
    p.textContent = record.text;
    article.appendChild(p);

    const link = document.createElement('a');
    link.setAttribute('data-testid', 'record-link');
    link.textContent = 'Read that paper';
    link.href = `./?day=${record.day}`;
    article.appendChild(link);

    recordsContainer.appendChild(article);
  }
}

async function fetchArchive() {
  try {
    const response = await fetch('/api/archive');
    
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }
    
    const data = await response.json();
    
    notice.hidden = true;
    archive.hidden = false;
    
    if (data.years.length === 0) {
      readout.textContent = 'No paper has been printed yet.';
    } else {
      readout.textContent = 'Every line is a day. Point at one, or press an arrow key, and open its paper.';
    }
    
    renderYears(data.years);
    renderRecords(data.records);
    
  } catch (error) {
    archive.hidden = true;
    notice.hidden = false;
  }
}

retryButton.addEventListener('click', () => {
  fetchArchive();
});

fetchArchive();