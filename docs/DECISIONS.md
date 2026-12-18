# Design decisions

Short notes on choices that aren't obvious from the code. Newest last.

## 1. One repository for the pipeline, API and web app

The parts share a data model and change together, and a single repository is easier to run and review.

## 2. Pinned PostGIS image, bound to localhost

`docker-compose.yml` pins PostgreSQL 17 with PostGIS 3.5 rather than using `latest`, because a
PostgreSQL major upgrade can't read an existing data volume. The port is only published on
`127.0.0.1`, since the default credentials are public.
