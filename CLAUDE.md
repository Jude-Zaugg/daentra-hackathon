# Daentra hackathon project

Team of three building a hackathon entry for Daentra (healthcare data). Read these two files first:

- `CONTEXT.md`: the challenge, judging criteria, what the hosts said, and the data research from the first day.
- `DIABETES_RESEARCH.md`: the team's diabetes decisions, three cautions to settle before building, the verified feature sources, and what is still open.

## Current direction (decided December 2, 2026)

A diabetes tool for hospitals:

- The hospital enters a zip code and a few adjustable inputs.
- A model runs live on a back end.
- A 3D map shows where diabetes is concentrated and what share is likely undiagnosed, so the hospital can place screening clinics and outreach.

The earlier ideas in `CONTEXT.md` (NYC city signals, start-of-month overdoses, layoff notices, crowd events) are background, not the plan. Partial NYC downloads in `data/raw` belong to those ideas.

## Deadlines

- Friday, December 4, noon: memo, GitHub repo link, short Loom video.
- Saturday, December 5, 9am: finalist live demo. Roughly one to two minutes, so the product has to be explainable in one sentence.

## Rules for this project

- **Public, free data only.** The judges penalise data that is expensive or hard to get.
- **Compare every prediction with a simple baseline** on data the model did not see in training.
- **Label what is observed, estimated or synthetic.** CDC PLACES values are model-based estimates, so do not train a model to predict them from demographics and call it accuracy.
- **Keep heavy computation off this Mac.** It has 8 GB of memory. Small models are fine; large ones go to the cloud.
- **Do not commit or push unless asked.** The team plans to use pull requests so Prelint (the co-sponsor's PR checker) can review them.
- **Explain things in plain language.** Not everyone on the team has a modeling background.

## Layout

| Path | What it is |
|---|---|
| `CONTEXT.md` | Challenge brief, host remarks, first-day data research |
| `DIABETES_RESEARCH.md` | Diabetes decisions, cautions, verified data sources, open items |
| `scripts/` | Data download scripts; each is safe to re-run and skips finished files |
| `data/` | Downloaded data (not committed) |
| `.venv/` | Python 3.12 environment; packages listed in `requirements.txt` |

## Accounts

The repo is `Jude-Zaugg/daentra-hackathon` (private). The terminal's GitHub login is `judezaugg`, which has push access as a collaborator.
