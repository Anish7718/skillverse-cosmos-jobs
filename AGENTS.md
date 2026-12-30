# Project rules
- Use Cosmos DB for NoSQL and Microsoft Entra ID for Azure authentication.
- Never commit .env, keys, subscription IDs, tenant IDs, or credentials.
- Keep SQL queries parameterized; do not use GROUP BY.
- jobs partition key: /city; profiles partition key: /id.
- The app must not create Azure databases or containers.
- Use synthetic sample data only.
