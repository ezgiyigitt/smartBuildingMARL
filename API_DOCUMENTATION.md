# API documentation

The live OpenAPI schema is served by FastAPI at `/docs` when the backend is running.

Phase 1 implements:

| Method | Path | Status |
| --- | --- | --- |
| GET | `/api/health` | implemented |
| GET | `/api/datasets` | implemented (registry only) |

Planned (not implemented until the corresponding phase):

| Method | Path | Phase |
| --- | --- | --- |
| POST | `/api/datasets/validate` | 2 |
| POST | `/api/comfort/train` | 3 |
| POST | `/api/comfort/predict` | 3 |
| POST | `/api/occupancy/train` | 3 |
| POST | `/api/occupancy/predict` | 3 |
| POST | `/api/experiments` | 5–8 |
| GET | `/api/overview` | 8, implemented (Phase 7 file only; missing file is not run) |
| GET | `/api/experiments` | 8, implemented (on-disk runs only) |
| GET | `/api/experiments/{id}` | 8, implemented |
| POST | `/api/training/start` | 8, implemented; returns immediately and does not train |
| GET | `/api/training/{id}/status` | 8, implemented |
| POST | `/api/training/{id}/stop` | 8, implemented |
| GET | `/api/results/{id}` | 8, implemented |
| GET | `/api/reports` | 8, implemented |
| GET | `/api/reports/{id}` | 8, implemented |
| GET | `/api/reports/{id}/export` | 8, implemented (`json`, `csv`, `pdf` of an existing file) |

Training endpoints must return a job id immediately. They must not block on RL.

Validation errors use HTTP 422 with Pydantic details. Domain errors use problem-style JSON: `code`, `message`, `details`.
