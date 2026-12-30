"""Load the job board documents into Cosmos DB. Safe to rerun: upsert resets sample records."""
from cosmos_store import JOBS, PROFILES, field_report, friendly_error, get_containers, get_settings, load_all, read_seed

try:
    containers = get_containers(get_settings())
    summary = load_all(containers)
except Exception as exc:
    raise SystemExit(f"ERROR: {friendly_error(exc)}")

for name in (JOBS, PROFILES):
    result = summary[name]
    per_item = result["total_ru"] / result["items"] if result["items"] else 0
    print(f"{name:9} {result['items']:3} items upserted   {result['total_ru']:8.2f} RU   "
          f"(about {per_item:.1f} RU per item)")

print("\\nFields in the job documents (schema variation):")
for row in field_report(read_seed(JOBS)):
    print(f"  {row['field']:22} in {row['in_documents']:2} of {row['of']}")
