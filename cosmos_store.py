"""
Cosmos DB data-access layer for RR Skillverse Careers.
Uses Microsoft Entra ID / Azure CLI credentials by default.
"""
import json
import os
from pathlib import Path

from azure.core import MatchConditions
from azure.cosmos import CosmosClient
from azure.cosmos.exceptions import CosmosHttpResponseError, CosmosResourceNotFoundError
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

load_dotenv()
HERE = Path(__file__).resolve().parent
JOBS, PROFILES = "jobs", "profiles"


def get_settings():
    endpoint = os.getenv("COSMOS_ENDPOINT", "").strip()
    if not endpoint:
        raise RuntimeError("COSMOS_ENDPOINT is missing. Copy .env.example to .env and set your account URI.")
    return {
        "endpoint": endpoint,
        "database": os.getenv("COSMOS_DATABASE", "careers").strip() or "careers",
        "key": os.getenv("COSMOS_KEY", "").strip(),
    }


def get_containers(settings):
    # Account keys are intentionally not used for Azure. COSMOS_KEY is only
    # supported for a local Cosmos DB emulator if the developer explicitly sets it.
    if settings["key"]:
        client = CosmosClient(settings["endpoint"], credential=settings["key"])
    else:
        credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
        client = CosmosClient(settings["endpoint"], credential=credential)
    db = client.get_database_client(settings["database"])
    return {
        JOBS: db.get_container_client(JOBS),
        PROFILES: db.get_container_client(PROFILES),
    }


def last_charge(container):
    headers = container.client_connection.last_response_headers or {}
    return round(float(headers.get("x-ms-request-charge", 0) or 0), 2)


def read_seed(name):
    return json.loads((HERE / "data" / f"{name}.json").read_text(encoding="utf-8"))


def load_all(containers):
    summary = {}
    for name in (JOBS, PROFILES):
        total = 0.0
        items = read_seed(name)
        for item in items:
            containers[name].upsert_item(item)
            total += last_charge(containers[name])
        summary[name] = {"items": len(items), "total_ru": round(total, 2)}
    return summary


def field_report(items):
    counts = {}
    for item in items:
        for key in item:
            if not key.startswith("_"):
                counts[key] = counts.get(key, 0) + 1
    return [
        {"field": key, "in_documents": count, "of": len(items)}
        for key, count in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    ]


def point_read(container, item_id, partition_value):
    try:
        item = container.read_item(item=item_id, partition_key=partition_value)
        return item, last_charge(container)
    except CosmosResourceNotFoundError:
        return None, last_charge(container)


def run_query(container, query, parameters=None, partition_value=None):
    options = {"partition_key": partition_value} if partition_value is not None else {
        "enable_cross_partition_query": True
    }
    items, total_ru = [], 0.0
    pager = container.query_items(
        query=query, parameters=parameters or [], **options
    ).by_page()
    for page in pager:
        items.extend(page)
        total_ru += last_charge(container)
    return items, round(total_ru, 2)


def jobs_in_city(container, city, skill):
    return run_query(
        container,
        "SELECT j.id, j.title, j.company, j.type, j.skills FROM j "
        "WHERE j.city = @city AND ARRAY_CONTAINS(j.skills, @skill)",
        [{"name": "@city", "value": city}, {"name": "@skill", "value": skill}],
        partition_value=city,
    )


def jobs_anywhere(container, skill):
    return run_query(
        container,
        "SELECT j.id, j.title, j.company, j.city, j.type FROM j "
        "WHERE ARRAY_CONTAINS(j.skills, @skill)",
        [{"name": "@skill", "value": skill}],
    )


def count_by_type(container, job_type):
    items, ru = run_query(
        container,
        "SELECT VALUE COUNT(1) FROM j WHERE j.type = @type",
        [{"name": "@type", "value": job_type}],
    )
    return (int(items[0]) if items else 0), ru


def matches_for(containers, profile_id):
    profile, ru1 = point_read(containers[PROFILES], profile_id, profile_id)
    if profile is None:
        return [], ru1

    jobs, ru2 = run_query(
        containers[JOBS],
        "SELECT j.id, j.title, j.company, j.city, j.type, j.skills FROM j "
        "WHERE ARRAY_CONTAINS(@cities, j.city) "
        "AND ARRAY_CONTAINS(@types, j.type) "
        "AND EXISTS(SELECT VALUE s FROM s IN j.skills WHERE ARRAY_CONTAINS(@skills, s))",
        [
            {"name": "@cities", "value": profile["preferred_cities"]},
            {"name": "@types", "value": profile["looking_for"]},
            {"name": "@skills", "value": profile["skills"]},
        ],
    )
    for job in jobs:
        common = [skill for skill in job["skills"] if skill in profile["skills"]]
        job["match"] = f"{len(common)}/{len(job['skills'])} skills"
        job["score"] = len(common) / max(len(job["skills"]), 1)
    jobs.sort(key=lambda job: (-job["score"], job["id"]))
    return jobs, round(ru1 + ru2, 2)


def _append_with_etag(container, item_id, partition_value, field, value, attempts=3):
    total_ru = 0.0
    for _ in range(attempts):
        item = container.read_item(item=item_id, partition_key=partition_value)
        total_ru += last_charge(container)
        if value in item.get(field, []):
            return False, round(total_ru, 2)
        item.setdefault(field, []).append(value)
        try:
            container.replace_item(
                item=item_id,
                body=item,
                etag=item["_etag"],
                match_condition=MatchConditions.IfNotModified,
            )
            total_ru += last_charge(container)
            return True, round(total_ru, 2)
        except CosmosHttpResponseError as exc:
            if exc.status_code != 412:
                raise
    raise RuntimeError("The item kept changing while saving. Please retry.")


def apply(containers, profile_id, job_id, city):
    added_job, ru1 = _append_with_etag(
        containers[JOBS], job_id, city, "applicants", profile_id
    )
    added_profile, ru2 = _append_with_etag(
        containers[PROFILES], profile_id, profile_id, "applied", job_id
    )
    return {"new_application": added_job or added_profile, "ru": round(ru1 + ru2, 2)}


def friendly_error(exc):
    message = str(exc)
    if "RBAC" in message or "does not have required" in message or "Forbidden" in message:
        return ("Azure sign-in succeeded, but data access was denied. Verify the Cosmos DB "
                "Data Contributor role assignment and allow a few minutes for propagation.")
    if isinstance(exc, CosmosResourceNotFoundError) or "NotFound" in message:
        return "Database/container/item not found. Check the database and container names, plus the partition key."
    if "429" in message or "TooManyRequests" in message:
        return "Cosmos DB throttled the request. Wait briefly and retry."
    if "CredentialUnavailable" in message or "az login" in message:
        return "Azure credentials unavailable. Run `az login` in this terminal and restart Streamlit."
    if "getaddrinfo" in message or "Name or service not known" in message:
        return "Cannot resolve the Cosmos endpoint. Check COSMOS_ENDPOINT in .env."
    return message
