# Cloud setup checklist

This checklist sets up the accounts and secrets that let the forecast run in the cloud. GitHub Actions runs the pipeline on a schedule and on demand, and keeps its state in a private Cloudflare R2 bucket. The site is deployed to Vercel on the Hobby plan (non-commercial). Nothing runs on a local machine after setup. Design and decisions: `docs/superpowers/specs/2026-11-13-cloud-forecast-design.md` (§5.2 where state lives, §5.5 automation) and [ADR-0023](../adr/0023-live-operation.md) (write-once live forecasts).

Provider steps cite the providers' own documentation [GUIDE]. Provider user interfaces move, so where a menu path is not certain the step says what to look for.

Never paste a secret value into a chat, an issue, a commit or a log. Store each value only in the GitHub secret named below.

## 1. Cloudflare

- [ ] Create a Cloudflare account, or sign in to an existing one.
- [ ] Create an R2 bucket. Any name works; it becomes the secret `R2_BUCKET`.
    - [ ] Choose the jurisdiction: none (the default) or EU ([docs](https://developers.cloudflare.com/r2/reference/data-location/)). Both work. An EU bucket keeps the data in the EU and has its own S3 endpoint, `<account id>.eu.r2.cloudflarestorage.com`; for it, set the repository variable `R2_JURISDICTION` to `eu` (step 6). The project's bucket is in the EU jurisdiction (owner, 2026-11-26).
- [ ] Keep public access off for the bucket: no `r2.dev` subdomain and no custom public domain (see the bucket's public-access settings, [docs](https://developers.cloudflare.com/r2/buckets/public-buckets/)). Buckets are private by default.
- [ ] Before adding a lock rule, check the prefix `state/forecast/live/` twice. A bucket lock rule cannot be removed in a hurry: while any rule exists, the bucket cannot be emptied or deleted, so a mistyped prefix is a clean-up problem.
- [ ] In the bucket's **Settings**, find the card titled **Bucket lock rules** (look for "bucket lock"). Add a rule with the name of your choice, the prefix `state/forecast/live/`, and retention set to indefinite. This keeps the live forecasts write-once ([docs](https://developers.cloudflare.com/r2/buckets/bucket-locks/)).
- [ ] Create two R2 API tokens. Open the R2 overview, then **Manage** next to **API Tokens** ([docs](https://developers.cloudflare.com/r2/api/tokens/)). If the form offers an account-owned token, prefer it over a user token: an account token keeps working if the person who made it leaves the account.
    - [ ] A token with the permission **Object Read & Write**, scoped to this bucket. Its Access Key ID and Secret Access Key become `R2_RW_ACCESS_KEY_ID` and `R2_RW_SECRET_ACCESS_KEY`;
    - [ ] A token with the permission **Object Read only**, scoped to this bucket. Keep its two values for the owner's DuckDB (see "Read-only key" below). Do not use the permission named Admin.
- [ ] Note the account ID. Press Cmd/Ctrl+K and choose **Copy account ID**, or find it under **Workers & Pages**, **Account Details** ([docs](https://developers.cloudflare.com/fundamentals/account/find-account-and-zone-ids/)). It becomes `R2_ACCOUNT_ID`. The S3 endpoint is `https://<account id>.r2.cloudflarestorage.com` for a bucket without a jurisdiction, and `https://<account id>.eu.r2.cloudflarestorage.com` for an EU bucket. A token scoped to an EU bucket gets `AccessDenied` through the endpoint without `.eu` (observed with both keys on the project's bucket, 2026-11-26) `[INF]`.

Cloudflare shows a token's secret access key once. Copy it into the secret store at once.

## 2. Vercel (Hobby)

- [ ] Create a Vercel account on the Hobby plan.
- [ ] Create the project from the command line, which needs no repository (the dashboard offers only a Git import or a template). In an empty local directory run `npx vercel@66.6.0 login`, then `npx vercel@66.6.0 project add rovellons`, then `npx vercel@66.6.0 logout`, so that no account-wide login stays on the machine ([docs](https://vercel.com/docs/cli/project)).
- [ ] In the project's **Settings → Build and Deployment**, keep the framework preset **Other**, turn on the **Override** toggle of the Build Command and leave the command empty, so that Vercel skips the build and serves the uploaded files as they are ([docs](https://vercel.com/docs/builds/configure-a-build#skip-build-step)). The site is built in GitHub Actions, and the `update` workflow uploads the built folder `web/out` with `vercel deploy web/out --prod` ([docs](https://vercel.com/docs/git/external-pipelines)). It is a plain folder upload, not a `--prebuilt` deployment.
- [ ] Leave the project's **Root Directory** empty (**Settings → Build and Deployment**). Two things depend on it. Vercel reads `vercel.json` from the Root Directory, so with `web` there the repository's `vercel.json` (Git deployments off) would be ignored. Vercel also applies the setting to command-line deploys, so a value there would change what the upload of `web/out` deploys ([docs](https://vercel.com/docs/builds/configure-a-build#root-directory)). The site's own `web/public/vercel.json` (clean URLs) is inside `web/out`, and is read from there.
- [ ] Keep **Directory Listing** off (**Settings → Advanced**; look for "Directory Listing"). The static export has folders without an `index.html` (for example `sobre/` next to `sobre.html`, and `data/`), which would otherwise show a file listing.
- [ ] Turn off Git deployments, so that a push never deploys a site without data. Do both:
    - [ ] the repository's `vercel.json` sets `"git": { "deploymentEnabled": false }`, which Vercel recommends for external pipelines ([docs](https://vercel.com/docs/git/external-pipelines#turn-off-automatic-git-deployments)). It is in the repository, and it works only while the Root Directory stays empty;
    - [ ] disconnect the Git repository under the project's **Settings → Git**, or never connect one ([docs](https://vercel.com/docs/project-configuration/project-settings)). A project that only receives command-line deploys needs no Git connection, and then no repository setting can trigger a build.

    An Ignored Build Step that skips every build (**Settings → Build and Deployment**) is not a substitute: a cancelled build still counts toward the Hobby quota.
- [ ] Create an access token limited to the project: on the account's **Tokens** page ([docs](https://vercel.com/docs/accounts/access-tokens)), choose the project `rovellons` as its scope, not all projects and never the full account (owner, 2026-11-26). A project-scoped token can act only on that project and cannot create other tokens ([changelog](https://vercel.com/changelog/project-scoped-tokens)). It becomes `VERCEL_TOKEN`. That such a token can also deploy is not stated in the docs; the first deploy checks it, and the fallback is a token scoped to the personal team, still not the full account.
- [ ] Note the project ID and the organisation ID. The simplest route is the REST API with the token: `GET https://api.vercel.com/v9/projects/rovellons` returns them as `id` and `accountId` (a Hobby account's `accountId` is its personal team, `team_…`). The project ID is also under the project's **Settings → General** ("Project ID"). They become `VERCEL_PROJECT_ID` and `VERCEL_ORG_ID`.

## 3. Copernicus Climate Data Store (CDS)

- [ ] Create an ECMWF account on the new Climate Data Store (`cds.climate.copernicus.eu`), or sign in to one.
- [ ] Open the ERA5-Land dataset's download page and accept its licence under **Terms of use**, at the bottom of the download form ([docs](https://cds.climate.copernicus.eu/how-to-api)). Terms are accepted per dataset, by hand.
- [ ] Log in and find the page that shows your personal access token (see the same how-to-API page for the key). Copy the token. It becomes `CDSAPI_KEY`.
- [ ] The API URL is `https://cds.climate.copernicus.eu/api`. It becomes `CDSAPI_URL`.

## 4. Earth Data Hub

- [ ] Sign in to the Earth Data Hub with a Destination Earth (DestinE) account. The login page redirects to the DestinE identity service, so an ECMWF or CDS account alone does not work ([docs](https://earthdatahub.destine.eu/getting-started)).
- [ ] Open the page of personal access tokens, `https://earthdatahub.destine.eu/quota-api-keys` (section "Personal access tokens"). Create a token there. It becomes `EDH_API_KEY`.

## 5. GBIF

- [ ] Use the existing GBIF account. Its user name becomes `GBIF_USER`, its password `GBIF_PWD`, and the e-mail address registered with it `GBIF_EMAIL`.

## 6. GitHub secrets

- [ ] In the repository, open **Settings → Secrets and variables → Actions** and add each of the thirteen secrets below, with exactly these names ([docs](https://docs.github.com/en/actions/security-guides/using-secrets-in-github-actions)).

The six data-source names (`GBIF_*`, `CDSAPI_*`, `EDH_API_KEY`) are the variables the pipeline reads from the environment (source: `pipeline/src/rovellons/update.py`, `CREDENTIAL_VARS`).

| Secret name | Where the value comes from |
|---|---|
| `R2_ACCOUNT_ID` | Cloudflare account ID (step 1) |
| `R2_BUCKET` | The name of the R2 bucket you created (step 1) |
| `R2_RW_ACCESS_KEY_ID` | The Access Key ID of the read-write R2 token (step 1) |
| `R2_RW_SECRET_ACCESS_KEY` | The Secret Access Key of the read-write R2 token, shown once (step 1) |
| `GBIF_USER` | Your GBIF user name (step 5) |
| `GBIF_PWD` | Your GBIF password (step 5) |
| `GBIF_EMAIL` | The e-mail address registered with GBIF (step 5) |
| `CDSAPI_URL` | `https://cds.climate.copernicus.eu/api` (step 3) |
| `CDSAPI_KEY` | The personal access token of the CDS (step 3) |
| `EDH_API_KEY` | The Earth Data Hub personal access token (step 4) |
| `VERCEL_TOKEN` | The Vercel access token (step 2) |
| `VERCEL_ORG_ID` | The Vercel organisation ID (step 2) |
| `VERCEL_PROJECT_ID` | The Vercel project ID (step 2) |

- [ ] For an EU bucket, add the repository **variable** (not a secret) `R2_JURISDICTION` with the value `eu`, under the **Variables** tab of the same page. Leave it unset for a bucket without a jurisdiction. `scripts/cloud/state.sh` and the `promote` workflow build the S3 endpoint from it, and refuse any other value.

## 7. Email notifications

- [ ] Keep GitHub's failed-workflow e-mail on. Look in your GitHub notification settings (from the inbox, **Manage notifications**, then **Notification settings**) for the Actions option that sends e-mail only for failed workflow runs. The exact label may differ. Scheduled runs notify the person who last edited the schedule or re-enabled the workflow, so that person must be the owner ([docs](https://docs.github.com/en/actions/monitoring-and-troubleshooting-workflows/notifications-for-workflow-runs)).

## Read-only key

The read-only R2 key (`R2_RO_ACCESS_KEY_ID`, `R2_RO_SECRET_ACCESS_KEY`) is for the owner's DuckDB only. It is never stored in GitHub, so it has no secret entry in the table above.

## After setup

The result is checked without reading any value:

- [ ] `gh secret list` shows exactly the thirteen names above, and `gh variable list` shows `R2_JURISDICTION` for an EU bucket.
- [ ] `aws s3 ls s3://$R2_BUCKET --endpoint-url <endpoint>` succeeds with each R2 key, where `<endpoint>` is the one from step 1 (with `.eu` for an EU bucket). An empty listing is fine.

Only after both checks does the first cloud workflow get written.
