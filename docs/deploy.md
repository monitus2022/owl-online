# Deploy

The API container is portable; what is not portable is the data and the
embedder. Read the two constraints before picking a host.

## Two runtime constraints

1. Corpus, index, lore and subject packs. The source text is copyrighted, so
   neither `chunks.jsonl` nor the vector index is in the image or the repo.
   - The host must be given both out of band, as a mounted volume or a private
     bucket, at `OWL_CHUNKS_PATH` and `OWL_INDEX_DIR`.
   - Build the index locally once (`uv run python scripts/build_index.py`) and
     upload `data/chunks.jsonl`, the index built with the same embedder
     (`data/index/titan/` for the Bedrock host), the authored `data/lore/` pack,
     `data/subjects/` and the exam store (`data/exams/exams.db`) if papers are
     served.
   - The index directory must be writable: Chroma opens its SQLite store
     read-write at startup, so mount it writable (or copy it to a writable path)
     rather than read-only.
   - The published subject packs live under `/data/subjects/`
     (`OWL_SUBJECTS_PATH`); `GET /v1/subjects` serves the valid published packs
     and skips drafts or broken ones.
   - The exam database lives at `/data/exams/exams.db` (`OWL_EXAM_STORE_PATH`)
     and holds the imported bank plus the persisted attempts and grades, so that
     path must be writable. Both stay on the same mounted volume and out of the
     image.

2. A query-time embedder. Retrieval embeds every question. There are two
   providers, and the index must be built with the same one:
   - `OWL_EMBEDDER_PROVIDER=local` (Ollama): for dev. Point `OWL_OLLAMA_BASE_URL`
     at the daemon, and use the index built with `qwen3-embedding:0.6b`.
   - `OWL_EMBEDDER_PROVIDER=bedrock` (Amazon Titan): the vendor path for cloud,
     no daemon needed. Build a separate index once:

     ```
     uv run python scripts/build_index.py --provider bedrock --index data/index/titan
     ```

     then set `OWL_EMBEDDER_PROVIDER=bedrock` and `OWL_INDEX_DIR=/data/index/titan`
     on the host. The slug guard keeps the two indexes apart.

## Run locally with Docker

```
docker build -t owl-online .
docker run --rm -p 8000:8000 \
  -v "$PWD/data:/data" \
  -e OWL_PROVIDER=openrouter \
  -e OWL_OPENROUTER_API_KEY=... \
  -e OWL_EMBEDDER_PROVIDER=local \
  -e OWL_OLLAMA_BASE_URL=http://host.docker.internal:11434 \
  -e OWL_RERANK_PROVIDER=bedrock \
  -e OWL_SESSION_SECRET=<long-random-value> \
  -e OWL_AWS_REGION=ap-northeast-1 \
  -e AWS_ACCESS_KEY_ID=... -e AWS_SECRET_ACCESS_KEY=... \
  owl-online
```

`host.docker.internal` reaches an Ollama daemon running on the host (macOS and
Windows; on Linux use the host gateway address).

Behind nginx, set the client IP and clear the Cloudflare header so a client
cannot supply either one. The app prefers `X-Real-IP`:

```
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header CF-Connecting-IP "";
```

If Cloudflare fronts nginx, `ngx_http_realip_module` is required, because
without it every request shares the edge address and the per-client IP caps
become per-edge. Fetch the ranges from
`https://www.cloudflare.com/ips-v4` and `https://www.cloudflare.com/ips-v6`:

```
real_ip_header CF-Connecting-IP;
set_real_ip_from 173.245.48.0/20;   # add every published range
real_ip_recursive on;
```

Then `$remote_addr` is the client and `X-Real-IP` carries it to the app.

`OWL_TRUSTED_PROXIES` defaults to loopback plus the Docker bridge
(`172.17.0.0/16`); widen it only for a proxy that is not on that bridge.

To use the Bedrock Llm instead of OpenRouter, set `OWL_PROVIDER=bedrock` and the
model, for example `OWL_BEDROCK_LLM_MODEL=qwen.qwen3-32b-v1:0` and
`OWL_BEDROCK_LLM_MAX_TOKENS=1024`. The model must be available in
`OWL_AWS_REGION`; check it once with `uv run python scripts/probe_bedrock.py`.
The instance role needs `bedrock:InvokeModel` and
`bedrock:InvokeModelWithResponseStream` on the model or inference-profile ARN.

The image is runtime-only:

- `uv sync --no-default-groups` installs `[project]` dependencies, including
  LangGraph and sse-starlette because the V2 API imports them.
- The `ingest` (PDF parsing) group is excluded, and chromadb's unused
  `kubernetes` and `onnxruntime` are excluded in `pyproject.toml`.
- The Dockerfile pins uv 0.13.1 and Python 3.12
  (`0.13.1-python3.12-trixie-slim`), copies `.python-version`, and sets
  `UV_PYTHON_PREFERENCE=system` plus `UV_PYTHON_DOWNLOADS=never`, so the build
  uses the image interpreter and never downloads a managed one from GitHub.
- The V1 image was about 215 MB; the V2 image adds LangGraph and SSE, so
  re-measure after the next build. It remains well within the host's 8 GB
  volume.

To keep Ollama next to the API instead, run both with Compose:

```yaml
services:
  api:
    build: .
    ports: ["8000:8000"]
    env_file: [.env]
    environment:
      OWL_OLLAMA_BASE_URL: http://ollama:11434
      OWL_CHUNKS_PATH: /data/chunks.jsonl
      OWL_INDEX_DIR: /data/index/chroma
    volumes: ["./data:/data"]
    depends_on: [ollama]
  ollama:
    image: ollama/ollama:latest
    volumes: ["ollama:/root/.ollama"]
volumes:
  ollama:
```

Then pull the embedding model once: `docker compose exec ollama ollama pull
qwen3-embedding:0.6b`.

## Deploy to a host

Any container host works (Fly.io, Render, Railway, a small EC2). The steps are
the same:

1. Push the image (or let the platform build the Dockerfile).
2. Set secrets as platform environment variables, never in the image:
   `OWL_OPENROUTER_API_KEY`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`,
   `OWL_AWS_REGION`, and any `OWL_*` overrides. Prefer an instance role over
   static keys where the platform supports it. Set `OWL_PROVIDER=bedrock` plus
   `OWL_BEDROCK_LLM_MODEL` and `OWL_BEDROCK_LLM_MAX_TOKENS` to use the Bedrock
   Converse path.
3. Attach the data volume at `/data` (or point `OWL_CHUNKS_PATH` /
   `OWL_INDEX_DIR` at the mounted files).
4. A query-time embedder. Use the vendor path, `OWL_EMBEDDER_PROVIDER=bedrock`
   (Amazon Titan), so no Ollama daemon is needed; the index must be built with
   the same embedder. See the two runtime constraints above.
5. Health check: `GET /health`.

For Fly.io, roughly: `fly launch --no-deploy`, add a volume mounted at `/data`,
`fly secrets set ...`, upload the data into the volume, then `fly deploy`.

## CI/CD (GitHub Actions)

`.github/workflows/deploy.yml` is the minimal pipeline: on a push to `main` it
builds the image, pushes it to ECR, and rolls it out on the EC2 instance over
SSM. It runs no tests and touches no data; the corpus and index are a one-time
upload (see below). The full pipeline (ECS, gated tests) stays in #37.

Repo secrets required:

| Secret | Value |
|---|---|
| `AWS_ACCESS_KEY_ID` | the `monitus-companion` IAM user access key |
| `AWS_SECRET_ACCESS_KEY` | the matching secret |

The workflow settings live in the `env:` block at the top of the file (region,
ECR repository, instance id, container name, host port, env-file path, data
dir, and the runtime values in the table below). Trigger it by pushing to
`main`, or run it manually with `workflow_dispatch`.

Repository variables (Settings > Secrets and variables > Actions > Variables)
control the non-secret runtime toggles. The workflow passes them with `-e`, and
`-e` overrides the same key in `owl.env`:

| Variable | Default | Purpose |
|---|---|---|
| `OWL_SUBJECTS_PATH` | `/data/subjects` | pack directory inside the container |
| `OWL_LESSON_MODE` | `false` | enable pack-grounded lesson answers |
| `OWL_LESSON_FALLBACK` | `true` | answer from labelled set texts when the pack does not cover the question |
| `OWL_GROUNDING_VERIFY` | `true` | validate the lesson core, drop unsupported factual sentences and abstain below the support floor (#375, #381); set `false` to restore token streaming |
| `OWL_PERSONA` | `false` | enable the professor voice |
| `OWL_PERSONA_SUBJECT` | `dada` | default API chat subject and card; independent of `OWL_LORE_SUBJECT`, which is the eval/direct-call default |
| `OWL_CORS_ORIGINS` | `https://owl.monitus.org` | comma-separated browser origins allowed to call the API; the Pages preview regex is separate |
| `OWL_EXAM_STORE_PATH` | `/data/exams/exams.db` | the imported bank plus persisted attempts; must be absolute and writable |
| `OWL_EXAM_JUDGE_CACHE_PATH` | `/data/exam_judge_cache.jsonl` | judge-response cache; must be absolute and writable, and survives a redeploy on the volume |

Short-term chat memory is on by default (`OWL_MEMORY_ENABLED=true`) and only
used when a request sends a `thread_id`. `OWL_MEMORY_WINDOW` (default 6) and
`OWL_MEMORY_TOKEN_BUDGET` (default 1200) bound the recent window and rolling
summary. Set these in `owl.env` if the defaults are wrong; the deploy workflow
does not inject them. Threads live in process memory and reset on restart;
threaded prompts include a bounded conversation block for follow-ups (except
the experimental multi-book path).

The claim validator uses `OWL_GROUNDING_VERIFY_PROVIDER` (default `openrouter`),
`OWL_GROUNDING_VERIFY_MODEL` (default
`mistralai/mistral-small-3.2-24b-instruct`) and
`OWL_GROUNDING_VERIFY_MIN_SUPPORT` (default 0.30).

- OpenRouter models use the `vendor/model` slug; Bedrock models use the
  `provider.model-id` form.
- A malformed pair disables verification and logs a warning instead of failing
  startup.
- It runs on every lesson route; the model pin is in `config/manifest.toml` under
  `[judge.claim]`.
- The deploy workflow does not inject the provider, model or floor, so set them
  in `owl.env` only if the defaults are wrong.

Set `OWL_LESSON_MODE=true` and `OWL_PERSONA=true`, make sure the packs you want
to serve exist under `/data/subjects/` (`charms`, `dada`, `herbology`,
`potions`, `transfiguration`), then run the deploy workflow. After the rollout,
`GET /v1/subjects` lists a pack per loaded subject and `lesson_subjects` names
the subjects whose lesson mode is live; a subject whose startup embedding fails
is skipped and keeps the corpus path. `docker restart` does not re-read env; the workflow recreates the
container with the variables.

The workflow always injects these eight keys (the repository variable or its
default), so they override `owl.env` even when no repository variable is set.
It also injects one fixed key that is not a repository variable:
`OWL_DEV_EVIDENCE=false`. That flag returns copyrighted chunk text when on, so
the workflow hard-codes it off; a repository variable with that name has no
effect. The file entries are only for manual `docker run` or Compose.
`OWL_LESSON_MODE` also needs a valid published pack for the request subject;
the default API subject is `OWL_PERSONA_SUBJECT` (default `dada`).

The exam store is not built by the deploy workflow. Upload `exams.db` to
`/data/exams/exams.db` out of band, or the exam routes stay empty. The store
path and the judge cache path must sit on the writable `/data` volume; the
container reads the bank at startup and writes attempts and grades beside it.
The rollout creates the store directory and refuses to start if either exam
path's directory is not writable, so a read-only volume fails before the
container replaces the running one.

After the deploy, check:

```
curl -s https://api.monitus.org/v1/subjects
curl -s "https://api.monitus.org/v1/exams?subject=dada"
```

Expect a summary per uploaded pack, `lesson:true` when the default subject's
selector is live (check `lesson_subjects` for the rest), plus a paper
descriptor for every subject whose bank was imported. A
`503 exam bank unavailable` from `/v1/attempts` means the store is missing or
not readable at `OWL_EXAM_STORE_PATH`.

### Rollout guard

`.github/workflows/deploy-guard.yml` runs when the `deploy` workflow completes
on `main`. It queries the run's jobs and fails unless a job named `deploy`
concluded `success`. A build-only run is therefore a red `deploy-guard` check,
not a green deploy with the old container still serving.

On 2026-11-09 the deploy run for `2c4fbe5` (run 42671829253, attempts 1-3)
concluded `failure`; its jobs API returns no jobs at all. The manual-dispatch
run 42673727721 concluded `failure` with only `build-and-push`.

- The image was in ECR, so the rollout was run manually over SSM and
  `https://api.monitus.org/` stayed live.
- Later pushes to `main` (`1c44f00`, `1f6c32d`, `b320e81`) created both jobs and
  succeeded, so the incident was transient rather than a workflow defect.
- The guard's conclusion check fails a failed run; its job check covers a future
  run that concludes success but has no `deploy` job.
- If the guard fails, run the SSM rollout manually, record the run id and the
  manual rollout here or in the pull request, and investigate the Actions run
  before the next merge.

The instance pulls the image with its own role
(`AmazonEC2ContainerRegistryReadOnly`) and calls Bedrock with its own role, so
no keys live on the host. The container binds `127.0.0.1:8000`; nginx terminates
TLS on 80/443 and proxies to it, and reads its runtime secrets from the env file
in the next section.

The root volume is 8 GB and `/data` (the corpus plus the index) shares it. The
V1 image was about 215 MB to download (about 590 MB on disk); re-measure the V2
image after the next build. A pull should still fit comfortably next to the
running one, and the rollout prunes the previous image after a successful start.
It still pulls first, so the old version keeps serving while the pull fits; only
on failure does it stop the container, prune unused images, and retry. That retry
is the one window where a failed deploy leaves the API down until the next
successful rollout. A larger or separate volume for `/data` remains the durable
fix.

### V1 host

| Field | Value |
|---|---|
| Live URL | `https://api.monitus.org` (Cloudflare proxy, Full strict) |
| Instance | `i-0bd80b876b2c1ab56` (t3.micro, Amazon Linux 2023) |
| Region | `ap-northeast-3` |
| Elastic IP | `13.208.134.172` |
| Instance role | `monitus-ec2-ecr-role` (`AmazonSSMManagedInstanceCore`, `AmazonEC2ContainerRegistryReadOnly`, `owl-online-bedrock`) |
| Bedrock policy | `owl-online-bedrock`: `bedrock:Rerank` on `*`, `bedrock:InvokeModel` on the Titan and rerank model ARNs, `bedrock:InvokeModel` plus `bedrock:InvokeModelWithResponseStream` on the Llm model ARN (or inference-profile ARN) in `ap-northeast-1`, and `bedrock:InvokeModel` on the APAC Nova Micro inference profile and the Nova Micro foundation models for the #327 classifier |
| Data volume | `/data` on the instance root volume |

The Bedrock Llm needs both invoke actions on the exact model or inference-profile
ARN. For the default on-demand model:

```
arn:aws:bedrock:ap-northeast-1::foundation-model/qwen.qwen3-32b-v1:0
```

If the chosen model is served through an inference profile, grant the same
actions on the profile ARN instead. Converse streaming fails without
`bedrock:InvokeModelWithResponseStream`.

The #327 residual classifier uses `apac.amazon.nova-micro-v1:0` in
`ap-northeast-1`. Grant `bedrock:InvokeModel` on the APAC inference profile and
on `amazon.nova-micro-v1:0` in the six APAC regions the profile routes to. The
instance policy uses the profile pattern
`arn:aws:bedrock:ap-northeast-1:079897132929:inference-profile/*`; the exact
profile id alone returned `AccessDeniedException` at runtime, while the
account-scoped profile wildcard succeeded. A missing grant is no override: the
classifier logs the provider error and the deterministic route stands.

## Log shipping

Application logs go to stdout, and Docker's json-file driver keeps them on the
host. A deploy removes the old container, which deletes its log file, so a
nightly copy would lose a day of logs on every rollout. Ship continuously
instead.

One-time AWS setup, with `LOG_BUCKET` and the instance role:

```
aws s3api create-bucket --bucket "$LOG_BUCKET" --region "$AWS_REGION" \
  --create-bucket-configuration LocationConstraint="$AWS_REGION"
aws s3api put-public-access-block --bucket "$LOG_BUCKET" \
  --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-lifecycle-configuration --bucket "$LOG_BUCKET" \
  --lifecycle-configuration '{"Rules":[{"ID":"expire-7d","Status":"Enabled",
  "Filter":{"Prefix":"owl-online/"},"Expiration":{"Days":7}}]}'
```

Attach `s3:PutObject` on `arn:aws:s3:::$LOG_BUCKET/owl-online/*` to the
instance role (`monitus-ec2-ecr-role`). No list or delete permission is needed.

Run Fluent Bit on the host. It tails the Docker json files, buffers on disk and
flushes every 30 seconds or 5 MB:

```
mkdir -p /var/lib/owl/fluent-bit
docker run -d --name owl-logs --restart unless-stopped \
  --log-driver=none \
  -e LOG_BUCKET="$LOG_BUCKET" -e AWS_REGION="$AWS_REGION" \
  -v /var/lib/docker/containers:/var/lib/docker/containers:ro \
  -v /var/lib/owl/fluent-bit:/var/lib/owl/fluent-bit \
  -v "$PWD/deploy/fluent-bit/fluent-bit.conf:/fluent-bit/etc/fluent-bit.conf:ro" \
  fluent/fluent-bit:3.1
```

`--log-driver=none` keeps the shipper from tailing its own output. The API
container keeps `--log-driver json-file` with `max-size=10m` and `max-file=3`,
so `docker logs` still works and a log burst cannot fill the 8 GB volume.

Rules:

- 7-day expiry is an S3 lifecycle rule, not a job.
- A shipper outage only delays the copy: Fluent Bit buffers on disk up to 512 MB.
- The tail covers every Docker container on the host; only the API and the shipper
run there. If the shipper is down long enough to fill that buffer, new records
are dropped; the API keeps serving.
- Logs carry ids, counts, timings and opaque session ids. Prompts, answers and
  student text are not logged, so nothing copyrighted or personal leaves the
  host through this path.

Verify with `aws s3 ls "s3://$LOG_BUCKET/owl-online/" --recursive | tail` and
`aws s3api get-bucket-lifecycle-configuration --bucket "$LOG_BUCKET"`.

## Latency triage

The app access line measures only the time after uvicorn receives the request,
so it cannot see a stall at the edge. The 2026-11-26 incident showed the shape:
the browser waited 55 s for `GET /v1/subjects`, while the app logged
`GET /v1/subjects -> 200 in 1ms` and a direct request to the Elastic IP
answered in 0.2 s. The public path through Cloudflare returned `522` and the
nginx access log recorded `499` when the client gave up.

Start with the layer, not the code:

1. Probe the origin directly, bypassing Cloudflare:
   `curl -sk --resolve api.monitus.org:443:13.208.134.172 https://api.monitus.org/health`
2. Probe the public URL in a loop and record status and time:
   `for i in $(seq 1 20); do curl -s -o /dev/null -w '%{http_code} %{time_total}\n' https://api.monitus.org/health; done`
3. Check the Cloudflare dashboard for `522`/`524`, origin response time and the
   origin record. One dead record in a multi-record set or a load-balancer pool
   produces this intermittent split.
4. Add `$request_time` and `$upstream_response_time` to the nginx `main` log
   format before the next incident. The default format cannot separate edge
   delay from origin processing:

   ```
   log_format main '$remote_addr - $remote_user [$time_local] "$request" '
                   '$status $body_bytes_sent "$http_referer" '
                   '"$http_user_agent" "$http_x_forwarded_for" '
                   'rt=$request_time urt=$upstream_response_time';
   ```
5. A `499` means the client closed before nginx answered; a `522` means
   Cloudflare could not connect at all. Neither is an app error.

The app is not the place to fix an edge stall. The client bounds both waits:
a `/v1/subjects` stall opens the room on static data after the grace, and a
chat stream stall (20 s for the response headers, 30 s without a data-bearing
event including the first gap) becomes a visible Try again. Per-API monitoring
and synthetic checks are tracked in #325.

## One-time host setup

The pipeline ships only the image. Do these once on the instance:

1. The ECR repository `owl-online` (the workflow creates it if missing).

2. The runtime env file, outside the repo and the image, at
   `/home/ec2-user/owl.env`:

   ```
   OWL_PROVIDER=openrouter
   OWL_OPENROUTER_API_KEY=...
   OWL_EMBEDDER_PROVIDER=bedrock
   OWL_CHUNKS_PATH=/data/chunks.jsonl
   OWL_SUBJECTS_PATH=/data/subjects
   OWL_LORE_PATH=/data/lore
   OWL_INDEX_DIR=/data/index/titan
   OWL_RERANK_PROVIDER=bedrock
   OWL_RERANK_CACHE_PATH=/data/rerank_cache.jsonl
   OWL_SESSION_SECRET=<long-random-value>
   OWL_TRUSTED_PROXIES=127.0.0.1/32,::1/128,172.17.0.1/32
   OWL_CHAT_PER_MINUTE=10
   OWL_CHAT_PER_DAY=100
   OWL_CHAT_IP_PER_DAY=100
   OWL_CHAT_CONCURRENT=2
   OWL_CHAT_DAILY_TOKEN_BUDGET=200000
   OWL_TRACE_FILE=/data/traces.jsonl
   OWL_AWS_REGION=ap-northeast-1
   OWL_CORS_ORIGINS=https://owl.monitus.org
   OWL_EXAM_STORE_PATH=/data/exams/exams.db
   OWL_EXAM_JUDGE_CACHE_PATH=/data/exam_judge_cache.jsonl
   # The deploy workflow injects these eight with -e; set the repository
   # variables to true to enable lesson and persona. The file entries are for
   # manual docker run or Compose use.
   OWL_LESSON_MODE=false
   OWL_LESSON_FALLBACK=true
   OWL_PERSONA=false
   OWL_PERSONA_SUBJECT=dada
   # Residual router classifier (#327). Shadow for the live comparison week,
   # then on; off keeps the deterministic router alone. The code default is off.
   OWL_INTENT_CLASSIFIER=shadow
   OWL_INTENT_CLASSIFIER_PROVIDER=bedrock
   OWL_INTENT_CLASSIFIER_MODEL=apac.amazon.nova-micro-v1:0
   OWL_INTENT_CLASSIFIER_TIMEOUT_S=1.5
   ```

   The workflow always injects `OWL_SUBJECTS_PATH`, `OWL_LESSON_MODE`,
   `OWL_LESSON_FALLBACK`, `OWL_PERSONA`, `OWL_PERSONA_SUBJECT`,
   `OWL_CORS_ORIGINS`, `OWL_EXAM_STORE_PATH` and
   `OWL_EXAM_JUDGE_CACHE_PATH` (repository variable or default), so they
   override the file even when no variable is set.

3. The data at `/data`: `chunks.jsonl`, the index built with the same
   embedder, `lore/` and `subjects/`. Build the Titan index locally, then
   upload them:

   ```
   uv run python scripts/build_index.py --provider bedrock --index data/index/titan
   # copy data/chunks.jsonl, data/index/titan/, data/lore/ and data/subjects/ to /data
   ls /data/subjects/dada/pack.toml
   ```

   The bank database is uploaded out of band and is not in the image. Snapshot,
   validate and upload it with:

   ```
   uv run python scripts/upload_exam_store.py --presign
   ```

   It writes a timestamped object plus `deploy/owl-exams.db` in the private
   bucket and prints a short-lived URL and the sha256. If the local store has
   served attempts, the script refuses it; pass `--allow-attempts` only if the
   host should inherit that local session history. Download the URL on the
   host to `/data/exams/exams.db`, verify the hash, then leave the file
   writable: the API persists attempts and grades in the same database. The
   rollout creates `/data/exams` and fails before replacing the container if
   the volume is not writable.

   ```
   ls -l /data/exams/exams.db
   ```

   After the next deploy, verify with the `/v1/subjects` check in the CI/CD
   section; lesson is true only when `OWL_LESSON_MODE` and the pack are set.
   Then check one exam route per imported bank:

   ```
   for subject in dada charms potions transfiguration herbology; do
     curl -s "https://api.monitus.org/v1/exams?subject=$subject"
   done
   ```

4. TLS. nginx terminates HTTPS on 443 with the Cloudflare Origin Certificate
   (`*.monitus.org`, from `s3://monitus-cloudflare-certs`) and proxies to the
   container on `127.0.0.1:8000`; port 80 redirects to 443. Cloudflare fronts
   `api.monitus.org` (proxied) in Full (strict) mode. Config lives at
   `/etc/nginx/conf.d/owl.conf`, certs at `/etc/nginx/owl/`.

## Cloudflare Pages

### The academy frontend (web/)

`web/` is a React + Vite app deployed as its own static site. Create a Pages
project connected to the repository and set:

| Field | Value |
|---|---|
| Root directory | `web` |
| Build command | `npm run build` |
| Output directory | `dist` |
| `NODE_VERSION` (build environment) | `22` |
| `VITE_OWL_API_BASE` (build environment, production and preview) | the API origin, for example `https://api.monitus.org` |

`VITE_OWL_API_BASE` is read at build time, not at runtime: an unset variable
bakes in the same-origin default and chat then calls Pages instead of the
API. Set it in both environments, or previews fail chat in ways production
will not reveal. `public/_redirects` serves `index.html` for deep links, so
`/venue/...` routes load on refresh. The `web` workflow
(`.github/workflows/web.yml`) runs the same build on every pull request.

CORS allows the project's Pages origin and previews through the scoped
`OWL_CORS_ORIGIN_REGEX` (`https://([a-z0-9-]+\.)?owl-online\.pages\.dev`); an
unrelated `*.pages.dev` project is rejected. The workflow injects
`OWL_CORS_ORIGINS` with `-e` (default `https://owl.monitus.org`), so set the
repository variable for a comma-separated list of additional origins. A host
`owl.env` edit does not take effect while the workflow injects the key.

Exam history and the attempt limits depend on the signed `owl_session` cookie.
When the Pages site is on `*.pages.dev` and the API is on `api.monitus.org`, the
cookie is third-party: `SameSite=None; Secure` in a cross-site page. Safari and
Firefox block third-party cookies by default, so attempt creation, grading and
history can land in different sessions. Serve the frontend from a `monitus.org`
subdomain, for example `owl.monitus.org`, so the cookie is same-site, or proxy
`/v1` through the Pages origin. Verify the exam flow in Safari and Firefox, not
only Chrome.

### The API host

The API host serves only the API. `GET /` returns a small JSON service
descriptor; the academy frontend is the Cloudflare Pages build. The old
single-file chat page (`app/api/static/index.html`) was removed so the API
origin cannot be used as a second chat surface. CORS allows the scoped
`https://([a-z0-9-]+\.)?owl-online\.pages\.dev` regex and the
`OWL_CORS_ORIGINS` list injected by the workflow.

## Check it

```
curl -s https://your-api-host/health
curl -si https://your-api-host/ | head -n 5
curl -s https://your-api-host/ask -H 'Content-Type: application/json' \
  -d '{"question":"..."}'
```

The root check must show `application/json`, not `text/html`. Cloudflare can
keep serving the cached HTML at `/` until the edge cache for that path is
purged; purge it after the deploy if the old page still appears.
