# The Daily Elixir

**[Open the live demo](https://developer-learner.github.io/the-daily-elixir/)**

[![A front page of The Daily Elixir: a town of three buildings with red windows, above the headline "Inspector All but Moves In at Testchat"](docs/preview.png)](https://developer-learner.github.io/the-daily-elixir/)

A newspaper that writes itself from git history. Each morning it prints yesterday's news about the projects on my Mac.

- **The town.** Every project is a building, taller for more changes. Its 24 windows are the hours of the day, red for the ones with work in them.
- **The news.** Headlines, weather and records are worked out from commits. A project left alone for long goes up on a "Missing" poster.
- **The columnist.** A local AI model writes a few sentences about the day. It gets only the day's facts, and a checker takes out sentences whose numbers or times the record does not show. It does not catch every wording. Those go under Corrections. Its other remarks are not checked.
- **The riddle.** "Whose work was this?" quotes one old commit and offers three projects. With only a few projects, some lines come round again and some days have no riddle.
- **The archive.** Every day since the first commit, on one page.

The demo is a fixed copy made from five public projects, June to December 2026. The app itself runs on my own computer, and nothing it reads leaves it.

## How it was built

The code was written by Qwen4 35B, running on my Mac, one file at a time, from specifications and tests that were fixed beforehand. The specifications and tests were written with Claude. My pipeline, [sw-dev-blueprint](https://github.com/developer-learner/sw-dev-blueprint), accepts a file only when it passes its tests. The app took four rounds and about an hour of pipeline time.

What that taught me:

- 13 of 32 files were right on the first try, and 7 of those were page designs the model only had to copy.
- Most failures came from gaps in the instructions, not from the model.
- Faults still got past the tests. They were found by reading the code and by using the app on real history.

The demo layer (`demo/`, `tools/`) was written afterwards, with Claude and outside that pipeline.

## Run it on your own projects

```bash
pip install -r requirements.txt
GAZETTE_ROOT=~/code uvicorn src.api:app --port 8860
```

Then open http://127.0.0.1:8860. `GAZETTE_ROOT` is the folder that holds your git projects; it is only ever read. The column needs an OpenAI-compatible model server, set with `GAZETTE_MODELS`. Without one, the paper is printed without a column.

FastAPI and plain JavaScript, no build step. Tests: `pytest` with Playwright.
