# ADR 0001: App stack is FastAPI + SQLite + React

- **Status:** Accepted
- **Date:** 2026-11-29

## Context
Problem 1702 asks for a website that turns news into a live safety map with filters, watch zones and alerts. We have about 12 hours. The research outputs (CSV, PNG, JSON, MD) already exist. `requirements.txt` already lists FastAPI and SQLAlchemy, and the frontend already has React 19, Vite, Tailwind 4, Leaflet and Recharts.

## Options considered
| Option | Why not chosen / chosen |
|---|---|
| **FastAPI + SQLite + React** | Chosen. Uses the libraries we already have. It's a real backend that later takes live ingestion and alerts, and SQLite is one file with no server to install |
| Streamlit | Fastest to build, but looks generic, throws away the React setup, and isn't a good fit for live alerts |
| React with static JSON | No backend, so live map, watch zones and alerts would need a rewrite later |

## Decision
- Backend: FastAPI (`backend/main.py`, routers in `backend/api/`), SQLAlchemy 2 ORM, SQLite file at `data/app.db`.
- Frontend: React 19 + Vite + Tailwind 4 + react-router + Leaflet + Recharts, calling the API via axios.
- The API contract lives in `docs/api-contract.md`, so backend and frontend can be built in parallel.

## Consequences
- The app runs locally with two commands, and the demo doesn't need cloud hosting.
- SQLite is enough for one city and a hackathon demo. Moving to Postgres later is a connection-string change.
