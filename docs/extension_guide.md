# Extension guide

Set stage-specific instructions under `prompts` in a YAML profile. Shared model instructions live in `resources/prompts/`. Specialist responsibilities live in `agents/`, and the base agent validates responses against the findings contract in `core/schema.py`.

To integrate a new backend, use the JSON command-adapter interface or extend `providers/backend.py`. Keep provider transport outside review logic. Add a synthetic fixture for protocol or schema changes and run the corresponding test tiers.
