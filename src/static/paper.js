import { drawSkyline } from "/static/skyline.js";

const earlierBtn = document.querySelector('[data-testid="earlier"]');
const laterBtn = document.querySelector('[data-testid="later"]');
const weatherEl = document.querySelector('[data-testid="weather"]');
const issueNumberEl = document.querySelector('[data-testid="issue-number"]');
const issueDateEl = document.querySelector('[data-testid="issue-date"]');
const paperEl = document.querySelector('[data-testid="paper"]');
const skylineEl = document.querySelector('[data-testid="skyline"]');
const leadHeadlineEl = document.querySelector('[data-testid="lead-headline"]');
const leadTextEl = document.querySelector('[data-testid="lead-text"]');
const leadDetailsEl = document.querySelector('[data-testid="lead-details"]');
const storiesEl = document.querySelector('[data-testid="stories"]');
const briefsEl = document.querySelector('[data-testid="briefs"]');
const briefListEl = document.querySelector('[data-testid="brief-list"]');
const missingEl = document.querySelector('[data-testid="missing"]');
const missingNameEl = document.querySelector('[data-testid="missing-name"]');
const missingTextEl = document.querySelector('[data-testid="missing-text"]');
const unreadableEl = document.querySelector('[data-testid="unreadable"]');
const noticeEl = document.querySelector('[data-testid="notice"]');
const noticeTextEl = document.querySelector('[data-testid="notice-text"]');
const retryBtn = document.querySelector('[data-testid="retry"]');

let currentDay = null;
let requestCount = 0;
let lastFailedDay = null;

function getInitialDay() {
  const params = new URLSearchParams(window.location.search);
  return params.get("day") || null;
}

function formatIssueNumber(num) {
  return "No. " + num.toLocaleString("en-US");
}

function utcDate(dateStr) {
  const [y, m, d] = dateStr.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d));
}

function toISODate(date) {
  const y = date.getUTCFullYear();
  const m = String(date.getUTCMonth() + 1).padStart(2, "0");
  const d = String(date.getUTCDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function shiftDay(dateStr, delta) {
  const d = utcDate(dateStr);
  d.setUTCDate(d.getUTCDate() + delta);
  return toISODate(d);
}

function setTurningDisabled(disabled) {
  if (earlierBtn) earlierBtn.disabled = disabled;
  if (laterBtn) laterBtn.disabled = disabled;
}

function showNotice(message) {
  if (paperEl) paperEl.hidden = true;
  if (noticeEl) noticeEl.hidden = false;
  if (noticeTextEl) noticeTextEl.textContent = message;
  setTurningDisabled(true);
}

function renderEdition(data) {
  if (paperEl) paperEl.hidden = false;
  if (noticeEl) noticeEl.hidden = true;

  if (weatherEl && data.weather) {
    weatherEl.innerHTML = "";
    const strong = document.createElement("strong");
    strong.textContent = data.weather.word;
    weatherEl.appendChild(strong);
    weatherEl.appendChild(document.createTextNode(data.weather.text));
  }

  if (issueNumberEl && data.number != null) {
    issueNumberEl.innerHTML = "";
    const strong = document.createElement("strong");
    strong.textContent = formatIssueNumber(data.number);
    issueNumberEl.appendChild(strong);
    issueNumberEl.appendChild(document.createTextNode("One reader"));
  }

  if (issueDateEl) {
    let dateStr = data.date_text || "";
    if (!data.complete) {
      dateStr += ". Late edition: the day is not over.";
    }
    issueDateEl.textContent = dateStr;
  }

  if (skylineEl && data.skyline) {
    skylineEl.innerHTML = "";
    const svg = drawSkyline(data.skyline);
    if (svg) skylineEl.appendChild(svg);
  }

  if (leadHeadlineEl) leadHeadlineEl.textContent = data.lead?.headline || "";
  if (leadTextEl) leadTextEl.textContent = data.lead?.text || "";

  if (leadDetailsEl) {
    leadDetailsEl.innerHTML = "";
    const details = data.lead?.details || [];
    for (const entry of details) {
      const li = document.createElement("li");
      li.setAttribute("data-testid", "lead-detail");
      li.textContent = entry;
      leadDetailsEl.appendChild(li);
    }
  }

  if (storiesEl) {
    storiesEl.innerHTML = "";
    const stories = data.stories || [];
    for (const story of stories) {
      const article = document.createElement("article");
      article.className = "story";
      article.setAttribute("data-testid", "story");
      const h3 = document.createElement("h3");
      h3.textContent = story.headline;
      const p = document.createElement("p");
      p.textContent = story.text;
      article.appendChild(h3);
      article.appendChild(p);
      storiesEl.appendChild(article);
    }
  }

  if (briefsEl && briefListEl) {
    briefListEl.innerHTML = "";
    const sentences = data.briefs || [];
    if (sentences.length === 0) {
      briefsEl.hidden = true;
    } else {
      briefsEl.hidden = false;
      for (const sentence of sentences) {
        const p = document.createElement("p");
        p.setAttribute("data-testid", "brief");
        p.textContent = sentence;
        briefListEl.appendChild(p);
      }
    }
  }

  if (missingEl && missingNameEl && missingTextEl) {
    if (data.missing) {
      missingEl.hidden = false;
      missingNameEl.textContent = data.missing.name || "";
      missingTextEl.textContent = data.missing.text || "";
    } else {
      missingEl.hidden = true;
    }
  }

  if (unreadableEl) {
    const list = data.unreadable || [];
    if (list.length === 0) {
      unreadableEl.hidden = true;
    } else {
      unreadableEl.hidden = false;
      unreadableEl.textContent = `No word reached us from ${list.join(", ")}.`;
    }
  }

  setTurningDisabled(false);
  if (earlierBtn) earlierBtn.disabled = !data.earlier;
  if (laterBtn) laterBtn.disabled = !data.later;

  document.dispatchEvent(new CustomEvent("paper", { detail: data }));
}

async function load(day) {
  const myRequest = ++requestCount;
  setTurningDisabled(true);

  try {
    const url = day ? `/api/edition?day=${encodeURIComponent(day)}` : "/api/edition";
    const response = await fetch(url);
    const data = await response.json();

    if (myRequest !== requestCount) return;

    if (!response.ok) {
      lastFailedDay = day;
      const detail = typeof data.detail === "string" ? data.detail : "The presses are down.";
      showNotice(detail);
      return;
    }

    lastFailedDay = null;
    currentDay = data.day;
    renderEdition(data);
  } catch {
    if (myRequest !== requestCount) return;
    lastFailedDay = day;
    showNotice("The presses are down.");
  }
}

function navigate(delta) {
  if (earlierBtn.disabled && laterBtn.disabled) return;
  const btn = delta === -1 ? earlierBtn : laterBtn;
  if (!btn || btn.disabled) return;

  const base = currentDay;
  if (!base) return;

  const nextDay = shiftDay(base, delta);
  const url = `/?day=${nextDay}`;
  history.pushState({ day: nextDay }, "", url);
  load(nextDay);
}

if (earlierBtn) earlierBtn.addEventListener("click", () => navigate(-1));
if (laterBtn) laterBtn.addEventListener("click", () => navigate(1));

document.addEventListener("keydown", (e) => {
  if (e.key === "ArrowLeft") navigate(-1);
  if (e.key === "ArrowRight") navigate(1);
});

window.addEventListener("popstate", () => {
  const day = getInitialDay();
  load(day);
});

if (retryBtn) {
  retryBtn.addEventListener("click", () => {
    const day = lastFailedDay !== null ? lastFailedDay : getInitialDay();
    load(day);
  });
}

currentDay = getInitialDay();
load(currentDay);