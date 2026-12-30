# RR Skillverse Careers — Cosmos DB Job Board

An interactive job-board project demonstrating **Azure Cosmos DB for NoSQL**, flexible JSON documents, partition-key design, query patterns, candidate matching, optimistic concurrency, and request-unit (RU) measurement.

## Live demo

The app supports an **offline Demo Mode** that runs without Azure credentials. Add the public Streamlit Community Cloud URL here after deployment.

## Features

- 30 sample job documents and 5 candidate profiles.
- Flexible JSON schema: job types can have different fields.
- Field-presence report across job documents.
- Point read, single-partition query, and cross-partition query demonstrations.
- Candidate-to-job matching using city, job type, and overlapping skills.
- Apply-to-job workflow with duplicate-application prevention.
- Session RU activity meter.
- Two data modes: offline Demo Mode and optional Azure Cosmos DB mode.

## Architecture

```text
Streamlit UI (app.py)
       |
       +-- Demo Mode (default)
       |      demo_store.py
       |      data/jobs.json + data/profiles.json
       |
       +-- Azure Cosmos DB mode (optional)
              cosmos_store.py
              Microsoft Entra ID / Azure CLI
              Cosmos DB for NoSQL
              jobs container: partition key /city
              profiles container: partition key /id
```

## Run locally — Demo Mode

Requirements: Python 3.11+.

```powershell
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd skillverse-cosmos-jobs

py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt

streamlit run app.py
```

Choose **Demo mode (offline)** in the sidebar. No Azure account, endpoint, key, or sign-in is needed.

> Demo Mode RU values are illustrative estimates. They are not actual Cosmos DB request charges.

## Optional — connect your own Azure Cosmos DB account

Azure mode is intended for users who create and configure their own Cosmos DB for NoSQL account. This repository contains no shared endpoint, account key, subscription ID, or credentials.

1. Create a Cosmos DB for NoSQL account and a database named `careers`.
2. Create container `jobs` with partition key `/city`.
3. Create container `profiles` with partition key `/id`.
4. Grant your signed-in Microsoft Entra identity the Cosmos DB Built-in Data Contributor data-plane role.
5. Configure your account's network/firewall to permit your client.
6. Copy `.env.example` to `.env` and set your own endpoint.
7. Sign in using Azure CLI and seed your own account.

```powershell
Copy-Item .env.example .env
# Edit .env and enter your own Cosmos DB endpoint.
az login
python seed.py
streamlit run app.py
```

Example `.env` values:

```dotenv
COSMOS_ENDPOINT=https://<your-account>.documents.azure.com:443/
COSMOS_DATABASE=careers
```

Do not add account keys or credentials to Git. The `.env` file is ignored by Git.

## Data and privacy

The included job listings and candidate profiles are fictional demonstration data. Do not put real applicant personal information into a public demo. Demo Mode changes are held in the Streamlit session and are not a production application database.

## Important implementation notes

- Jobs use `/city` because city-scoped job searches are a primary access pattern.
- Profiles use `/id` because profiles are typically retrieved by their unique identifier.
- Azure mode measures RU charges from Cosmos DB responses.
- Demo Mode uses clearly labelled illustrative RU estimates.
- Application updates to the job and profile documents are separate item writes; they are not a single cross-container transaction.

## Screenshots

Add the four tested UI screenshots to `docs/screenshots/`:

- `01-documents.png`
- `02-three-ways-to-read.png`
- `03-match-and-apply.png`
- `04-ru-meter.png`

## Tech stack

Python · Streamlit · Azure Cosmos DB for NoSQL · Azure Identity · JSON · Microsoft Entra ID

## License

Add a license before accepting external contributions or reuse. Until then, all rights are reserved by the repository owner.
