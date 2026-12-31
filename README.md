# xWAR Engine

xWAR Engine projects future MLB player performance (next-season batting and pitching lines) using XGBoost, served as a live web app. Under the XGBoost projections sits a comparable engine: a GMM archetype model plus kNN similarity that finds each player's closest historical analogues.

<img width="1508" height="744" alt="Screenshot 2026-07-29 at 11 16 32 AM" src="https://github.com/user-attachments/assets/03650dc7-733a-4e16-864f-460131d6306b" />

<img width="1495" height="751" alt="Screenshot 2026-07-29 at 11 17 18 AM" src="https://github.com/user-attachments/assets/6a08853b-1aad-4036-8701-1ebd5988cee4" />

<img width="1503" height="749" alt="Screenshot 2026-07-29 at 11 17 34 AM" src="https://github.com/user-attachments/assets/63c6f739-dd85-4d8b-bb8b-82e814fc1cf8" />

The site is a static snapshot of the 2026 season: projections are exported as JSON, which a React frontend on Vercel serves directly. The AWS stack that built the data was retired in December 2026 to save costs, so nothing updates automatically.

The data came from a three-stage lake. A daily EventBridge triggered Step Functions pipeline ingested Statcast, running, defence, and bio data, built features and standard stat lines, and produced model-ready matrices. Each stage was an independent Lambda so a partial failure didn't fail the run, and projections were generated from the gold layer.

For batters the engine projects PA, AVG/OBP/SLG, wOBA, HR, SB, K%, and BB%.
For pitchers, IP, ERA, FIP, K%, BB%, and WHIP.

## Architecture

The website is fully static: Vercel serves the React SPA together with JSON
exported from the data lake (`frontend/public/data/`), so it makes no AWS calls.
To refresh the data, see [frontend/README.md](frontend/README.md#refreshing-the-data).

The export reads a local copy of the lake through the original API's handlers.
The AWS half of the diagram is retired; its code and Terraform are still in the
repo and describe how the lake was built.

```
                ┌──────────────┐  static JSON  ┌──────────────────┐
   Vercel ──►   │ React SPA    │ ◄──────────── │ export_static    │  (src/api/)
                └──────────────┘ public/data/  └────────▲─────────┘
                                                        │ gold / models
                                               ┌────────┴─────────┐
                                               │  Data lake copy  │  (was S3)
                                               │  bronze / silver │
                                               │  gold / models   │
                                               └────────▲─────────┘
                                                        │
                ┌───────────────────────────────────────┴──────────────┐
                │ RETIRED: Step Functions pipeline, daily 22:00 UTC    │
                │   bronze → silver → gold Lambda chain                │
                │   src/data_pipeline/{bronze,silver,gold}, docker/    │
                └──────────────────────────────────────────────────────┘
```

| Layer        | Lives in                                    | Deploys via              |
| ------------ | ------------------------------------------- | ------------------------ |
| Frontend     | `frontend/` (Vite + React + TS, Tailwind)   | Vercel (auto on push)    |
| Static export | `src/api/export_static.py`                 | Run locally, commit the output |
| HTTP API     | `src/api/` + `docker/api/`                  | Retired (was Lambda); handlers used by the export |
| Pipeline ETL | `src/data_pipeline/{bronze,silver,gold}/`   | Retired (was Lambda)     |
| ML training  | `src/ml/`                                   | Manual / batch CLI       |
| Infra        | `terraform/`                                | Retired; nothing is deployed |

## Data pipeline

> **Retired December 2026.** This describes the pipeline as it ran on AWS. The
> stage code expects an S3 bucket, and none is deployed.

One EventBridge rule (22:00 UTC daily, after the upstream APIs had published the
prior day's data) started the `xwar-engine-data-pipeline` Step Functions state
machine, which ran the three stage Lambdas as a dependency chain — each stage
waited for the previous one and the chain stopped on a full failure (partial
results proceeded):

| Order | Lambda | Orchestrates | Reads | Writes |
| ----- | ------ | ------------ | ----- | ------ |
| 1 | `xwar-engine-bronze-ingestion` | statcast, running, defence, bio, standard (`bronze_build`) | pybaseball / MLB APIs | `bronze/*` |
| 2 | `xwar-engine-silver-feature-build` | archetype features + standard stats (`silver_build`) | bronze | `silver/{role}/` |
| 3 | `xwar-engine-gold-preprocessing` | archetype preprocessing + performance matrices (`gold_build`) | silver | `gold/features/{archetypes,performance_prediction}/{role}/` |

ML stages (XGBoost, archetype clustering, KNN similarity, Marcel baseline) were run
manually via the CLIs under `src/ml/`. They read `gold/features/` and split
their outputs by consumer:

| Prefix                                    | Holds                                              |
| ----------------------------------------- | -------------------------------------------------- |
| `gold/features/{dataset}/{role}/year=Y/`  | model-ready feature tables (`archetypes`, `performance_prediction`) |
| `gold/predictions/{artifact}/{role}/year=Y/` | inference outputs meant to be served                |
| `models/{model}/{role}/year=Y/`           | fitted estimators + training/evaluation metadata     |

Keys are built by `src/common/lake_keys.py` — add prefixes there, not inline.

## Layout

```
src/
  api/                  # HTTP API Lambda handler + static export for the site
  common/               # shared S3 / settings / runtime helpers
  data_pipeline/        # bronze → silver → gold ETL
    bronze/             # Statcast / running / defence / player-bio ingest
    silver/             # silver_build.py orchestrates both silver steps
      archetype_features/  # bronze → silver archetype feature build
      standard_stats/      # bronze → silver standard stat-line tables
    gold/               # silver → gold preprocessing (gold_build.py orchestrates)
  ml/
    archetypes/         # archetype clustering, labeling, finetune sweeps
    knn_neighbours/     # KNN similar-players similarity
docker/                 # Dockerfiles + requirements per Lambda image
frontend/               # React + TS SPA (Vercel)
terraform/              # IaC for the retired AWS stack
tests/                  # pytest
```
