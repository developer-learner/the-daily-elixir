// Lets the app's own pages run without its server: every request is answered from
// the files in data/, and guesses and answers stay in this browser.
{
  const OPENING = "2026-12-22";
  const CODE = "https://github.com/developer-learner/";
  const PROJECTS = {
    "Testchat": ["testchat", "A private chat app for AI models that run on your own computer."],
    "Vortex": ["vortex", "One place that installs, runs and serves every local AI model on a Mac."],
    "Sw Dev Blueprint": ["sw-dev-blueprint", "A pipeline that accepts AI-written code only when it passes fixed specifications and tests."],
    "Trackpad Volume": ["trackpad-volume", "Volume and brightness on a Mac, by sliding two fingers on the trackpad."],
    "Masterlist": ["masterlist", "A to-do app for the phone that works offline."],
  };
  const files = {};
  const serverless = window.fetch.bind(window);
  const file = (name) => (files[name] ??= serverless(`./data/${name}.json`).then((r) => r.json()));
  const answer = (body, status = 200) => new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  const refuse = (status, detail) => answer({ detail }, status);
  const read = (name) => { try { return JSON.parse(localStorage.getItem(`daily-elixir-${name}`)) || {}; } catch { return {}; } };
  const keep = (name, value) => { try { localStorage.setItem(`daily-elixir-${name}`, JSON.stringify(value)); } catch { /* a private window: it lasts until the page closes */ } };

  async function riddle(day) {
    const today = (await file("riddles"))[day];
    if (!today) return refuse(404, "There is no riddle in this paper.");
    const guesses = read("guesses");
    const mine = guesses[day];
    const all = Object.values(guesses);
    return answer({
      text: today.text, choices: today.choices, guess: mine?.choice ?? null, answer: mine ? today.answer : null,
      origin: mine ? { day: today.day, date_text: today.date_text } : null,
      right: all.filter((g) => g.right).length, asked: all.length,
    });
  }

  const routes = {
    async edition(query) {
      const papers = await file("papers");
      const paper = papers[query.get("day") || OPENING];
      if (!paper) return refuse(404, "This copy has no paper for that day.");
      const missing = paper.missing && { ...paper.missing, answer: read("answers")[paper.missing.project] ?? null };
      return answer({ ...paper, missing });
    },
    async column(query) {
      const column = (await file("columns"))[query.get("day")];
      return column ? answer(column) : refuse(404, "No column.");
    },
    riddle: (query) => riddle(query.get("day")),
    async archive() { return answer(await file("archive")); },
    async guesses(_, body) {
      const today = (await file("riddles"))[body.day];
      const guesses = read("guesses");
      if (today && !guesses[body.day]) keep("guesses", { ...guesses, [body.day]: { choice: body.choice, right: body.choice === today.answer } });
      return riddle(body.day);
    },
    async answers(_, body) {
      keep("answers", { ...read("answers"), [body.project]: body.answer });
      return answer(null, 204);
    },
  };

  window.fetch = async (url, options) => {
    const [path, query] = String(url).split("?");
    const route = path.startsWith("/api/") && routes[path.slice(5)];
    return route ? route(new URLSearchParams(query), options?.body && JSON.parse(options.body)) : serverless(url, options);
  };

  // The buildings can be opened.
  function show(card, name, changes) {
    const [folder, words] = PROJECTS[name] ?? [];
    const title = document.createElement("h3");
    title.textContent = name;
    const text = document.createElement("p");
    text.textContent = `${words ?? ""} ${changes === 1 ? "One change" : `${changes} changes`} that day.`.trim();
    card.replaceChildren(title, text);
    if (folder) {
      const link = document.createElement("a");
      link.href = CODE + folder;
      link.textContent = "See the project";
      card.append(link);
    }
  }

  document.addEventListener("paper", ({ detail }) => {
    const town = document.querySelector(".town");
    town.parentNode.querySelector(".demo-card")?.remove();
    town.querySelector("figcaption").textContent = "The town that day. Every building is a project, taller for more changes. Its 24 windows are the hours, midnight at the top left. Red means the lights were on. Press a building to see what it is.";
    if (!detail.skyline.length) return;
    const card = document.createElement("div");
    card.className = "demo-card";
    card.setAttribute("role", "status");
    town.after(card);
    town.querySelector("svg").setAttribute("role", "group");
    const buildings = [...town.querySelectorAll('[data-testid="building"]')];
    const choose = (building) => {
      const name = building.dataset.name;
      buildings.forEach((b) => b.setAttribute("aria-pressed", String(b === building)));
      show(card, name, detail.skyline.find((b) => b.name === name).changes);
    };
    buildings.forEach((building, i) => {
      building.dataset.name = detail.skyline[i].name;
      building.setAttribute("role", "button");
      building.setAttribute("tabindex", "0");
      building.setAttribute("aria-label", detail.skyline[i].name);
      building.addEventListener("click", () => choose(building));
      building.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") { event.preventDefault(); choose(building); }
      });
    });
    choose(buildings[0]);
    // On a phone the street is wider than the screen: start in the middle of town.
    const street = town.querySelector("[data-testid=skyline]");
    street.scrollLeft = (street.scrollWidth - street.clientWidth) / 2;
  });
}
