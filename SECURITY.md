# Security policy

## Credentials

API keys and tokens are read from environment variables. Firestore uses Google Application Default Credentials through `gcloud auth application-default login`; no service-account key is required in the repository.

Local `.env` files, SQLite databases, credential JSON files, private keys, and caches are ignored by Git. `app/config.py` also redacts common Google keys, GitHub tokens, and bearer tokens before they reach logs or proof output.

---

## Agent permissions

Gemini agents interpret evidence and submit typed bids. They do not execute tools directly.

Google OR-Tools selects the recovery crew. [`ExecutionPolicy`](app/execution/policy.py) then checks the active award, coalition membership, tool allowlist, and expected world version before each mutation. Actions use idempotency keys and produce receipts.

---

## Reporting a problem

For a security issue or exposed credential, contact Syed Muhammad Saad at `syesaad159@gmail.com`. Please do not open a public issue for a vulnerability.
