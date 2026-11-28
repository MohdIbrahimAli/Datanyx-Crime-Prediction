# ADR 0005: Light civic dashboard UI

- **Status:** Accepted
- **Date:** 2026-11-29

## Context
The audience is police leadership, municipal authorities and residents. The team chose between a dark "command centre" look and a light civic dashboard.

## Decision
A light civic dashboard:
- White or very light slate backgrounds, slate text, one civic blue accent (`#1d4ed8`).
- Status colours with meaning only: green = confirmed, amber = likely / medium, red = unverified rumour / high alert.
- Left navigation with 6 pages: Overview, Live Map, Trends, Alerts, Model Lab, Methodology.
- Card layout, Inter font, generous spacing, readable on a projector, and still usable at 375 px phone width.
- Map tiles: CARTO Positron (light, free, no key).

## Consequences
Reads like a municipal or police portal, and is easy for residents to read. Any colour beyond the status set needs a reason.
