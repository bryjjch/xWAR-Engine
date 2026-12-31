# xWAR Engine Frontend

React + TypeScript SPA for the xWAR Engine projection dashboard. Built with
Vite, Tailwind v4, PrimeReact, TanStack Query, and React Router.

Pages:

- **Projections** (`/`) — projected vs. season-to-date-actual leaderboards for
  the current season, with batter/pitcher and XGBoost/Marcel toggles, plus
  player search.
- **Player Detail** (`/player/:playerId`) — projection vs. actuals, season
  history (with Statcast), GMM archetype fit, and nearest-neighbor comparables.
- **Model Accuracy** (`/accuracy`) — XGBoost vs. Marcel backtest summary and
  per-year detail.

## Local development

```bash
cd frontend
npm install      # first time only
npm run dev      # http://127.0.0.1:5173
```

There is no backend: every page reads static JSON from `public/data/`, which is
committed to the repo.

### Refreshing the data

`src/api/export_static.py` writes `public/data/` by running the API's own route
handlers over the data lake. From the repo root, with the project's Python
environment active:

```bash
# Local mirror of the lake (see src/api/data_loader.py); omit to read S3
export WEBAPP_DATA_DIR=/path/to/lake
python -m src.api.export_static --year 2026
```

`--year` is the season the whole site shows; accuracy backtests stop at the
season before it. Commit the result and push to publish.

## Production (Vercel)

1. Import this repo into Vercel; set the **Root Directory** to `frontend`.
2. Vercel auto-detects Vite — no build configuration or environment variables
   needed.

## Scripts

| Command           | Description                                |
| ----------------- | ------------------------------------------ |
| `npm run dev`     | Vite dev server                       |
| `npm run build`   | Typecheck + production bundle to `dist/`   |
| `npm run preview` | Serve the production build locally         |
| `npm run lint`    | ESLint                                     |

## Layout

```
src/
  components/    # AppShell, Sidebar, Topbar, LeaderboardTable, PlayerSearch,
                 # ArchetypeProbs, RoleSelect, ModelSelect, SearchInput, ErrorBanner
  pages/         # Home, PlayerDetail, Accuracy
  lib/           # data loader, types, stats formatting, theme, queryClient, utils
  App.tsx        # routes
  main.tsx       # mount + providers (PrimeReact, React Query, Router)
```
