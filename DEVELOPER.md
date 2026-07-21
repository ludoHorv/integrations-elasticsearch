# Developer Guide — Local Development

## Architecture

One dev container runs the whole stack; your working copy is bind-mounted into it:

```
browser ──HTTPS:3004──> nginx (container :3000, self-signed cert)
                          ├── /elasticsearch_integration  → vite dev server (:8084, HMR)
                          ├── /elasticsearch_integration/dataloop.json → dataloop_dev.json
                          └── /api                        → FastAPI/uvicorn (:5463, reload)
```

In production the same FastAPI app is launched by `scripts/main.py` (`Runner`, custom-server pattern) and the panel is served from the prebuilt `panels/elasticsearch_integration/`.

## Run it

```bash
docker build -f local.Dockerfile -t elasticsearch-demo .

docker run --name dev -p 3004:3000 -it \
  -v "${PWD}:/tmp/app" -v /tmp/app/node_modules \
  -e ELASTIC_API_KEY=your-es-key \
  -e DL_GOOGLE_API_KEY=your-gemini-key \
  elasticsearch-demo
```

- The two env vars feed `scripts/app.py` (search + query embedding). Without them the backend starts but searches fail.
- The anonymous `node_modules` volume keeps Linux binaries out of your Windows folder and makes npm reliable (rename races on the bind mount otherwise).
- Panel URL: `https://localhost:3004/elasticsearch_integration` — **https**, and click through the self-signed-cert warning. To use it inside the Dataloop console, install the dev app from `https://local.dataloop.ai:3004/elasticsearch_integration/dataloop.json`.
- A second terminal into the running container: `docker exec -it dev bash`.

## Editing

| You change | What happens |
|---|---|
| `src/**` | Vite HMR updates the browser in ~0.5 s |
| `scripts/app.py` | uvicorn `--reload` restarts the backend |
| `package.json`, Dockerfiles, `scripts/main.py` | Ctrl+C, rebuild image, rerun |

File watching runs in **polling mode** (`vite.config.ts` `server.watch`, `WATCHFILES_FORCE_POLLING` in `start_dev.sh`) because inotify events don't cross a Windows bind mount. Keep the vite `ignored` list intact — polling `.venv`/`panels` over the mount kills performance.

## Production build & deploy

```bash
npm run build                                   # -> panels/elasticsearch_integration/
python scripts/install.py --project_id <ID>     # publish + install the panel app
python nodes/export/install.py --project_id <ID># publish + install the export node app
```

## Dell-network notes

`local.Dockerfile` bakes in corporate-proxy support: the CA bundle (`certs/dellca2018-bundle.crt` — gitignored, fetch from `https://pki.dell.com/linux/dellca2018-bundle.crt`) is installed system-wide and exported via `PIP_CERT`/`REQUESTS_CA_BUNDLE`/`SSL_CERT_FILE`/`NODE_EXTRA_CA_CERTS`, and pip uses the internal Artifactory mirror (`PIP_INDEX_URL`). **On non-Dell machines**: remove the `COPY certs/...` + `update-ca-certificates` lines and those ENV vars — plain PyPI works fine.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| "400 Bad Request" in browser | You used `http://` — the container listens for `https://` |
| `./start_dev.sh: cannot execute: required file not found` | CRLF line endings; `.gitattributes` forces LF, but if it recurs: `sed -i 's/\r$//' start_dev.sh nginx.conf` |
| npm `ENOTEMPTY` rename errors | Shared `node_modules` on the bind mount — use the anonymous volume from the run command above |
| 502 on the panel, vite says ready | IPv4/IPv6 loopback mismatch — vite and nginx are both pinned to `127.0.0.1`; don't change `server.host` back to `localhost` |
| ES rejects search/export with dims mismatch | Index was created for a different embedding size — delete the index (`DELETE /<dataset_id>`) and re-export |
| RRF error `rank_window_size >= size` | Raise `rank_window_size` with `SIZE` in `scripts/app.py` (already wired) |
| Engine stuck "Starting Docker Engine" | Quit Docker Desktop from the tray, `wsl --shutdown`, relaunch |
