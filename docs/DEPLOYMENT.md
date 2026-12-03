# Deploying Lexis to the Hugging Face Space

Target: the Docker Space `25f3001314/Bachao` (README front matter: `sdk: docker`,
`app_port: 7860`). The Space builds the repository's `Dockerfile`, which builds the
frontend, installs the backend, and downloads the two pinned models (GPT-2 ONNX for AI
detection, GECToR ONNX for grammar).

## Space secrets (Settings → Variables and secrets)

| Name | Required | What it does |
| --- | --- | --- |
| `LEXIS_JWT_SECRET` | **yes** | Signs login tokens. The app refuses to start in production without it. Use a long random value, e.g. `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Never reuse a secret that has been shared anywhere. |
| `SARVAM_API_KEY` | no | Turns on AI proofreading, rewriting and source support labels. Without it these options are hidden; everything else works. |
| `OPENALEX_API_KEY` | no (recommended) | Free key from openalex.org. Without it OpenAlex allows about 100 searches a day for the whole server; Crossref is used when it runs out. |
| `LEXIS_HTTP_CONTACT` | no | Operator contact (URL or email) added to the User-Agent; Wikipedia gives identified clients higher rate limits. Never a user's address. |
| `LEXIS_CITATIONS_ENABLED` | no | `false` turns Find sources and the originality check off. |

Storage on a free Space is not persistent: the SQLite database and uploads live in `/tmp`
and are lost when the Space restarts. Accounts and documents then have to be created again.

## Automatic deploy (GitHub Actions)

`.github/workflows/deploy-hf-space.yml` pushes to the Space on every push to `main` or
`ccr-bf359cca-nshgsu`, and on a manual run. It needs the repository Actions secret
`HF_TOKEN` (a Hugging Face token with write access to the Space); without it the run fails
with a clear error and nothing is deployed. The Space's `main` must be a fast-forward of the
pushed branch.

## Manual push (from a machine with Space write access)

```bash
# once: add the Space as a remote (token with write access, from huggingface.co/settings/tokens)
git remote add space https://huggingface.co/spaces/25f3001314/Bachao
# deploy the tested branch to the Space's main branch
git push space ccr-bf359cca-nshgsu:main
```

Git asks for a username (your HF user) and a password (the token). Do not put the token
in the remote URL or in any file in the repository.

## Check the deployment

1. The Space's build log ends with the image built and "Running".
2. `https://25f3001314-bachao.hf.space/api/health` returns `{"status":"ok", ...}`
   (`ai_proofreading` is `true` only if `SARVAM_API_KEY` is set).
3. Sign up, upload a short TXT, open it: grammar suggestions appear (the "Grammar model"
   badge shows GECToR loaded), the Sources tab lists claims, "Find sources" returns papers.
4. Optional: `BASE_URL=https://25f3001314-bachao.hf.space node frontend/e2e/journeys.cjs --network`.

## Verified locally on 2026-12-03

The image was built and run with `LEXIS_JWT_SECRET` set: both models loaded, the SPA and
API were served on 7860, and all Playwright journeys passed against it — with the outside
services reachable (`--network`) and unreachable (`--apis-down`). Without
`LEXIS_JWT_SECRET` the container refuses to start, as intended. (The sandbox needed its
own proxy certificate injected into a temporary copy of the Dockerfile; the repository's
Dockerfile is unchanged.)
