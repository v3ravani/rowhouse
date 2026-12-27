# Adaption Integration

Rowhouse uses the official `adaption` Python SDK (`adaption-0.21.0`) exclusively on the backend (`backend/app/services/ai/adaption_service.py`). No other AI provider SDKs are used, and the API key is never exposed to the browser.

## Configuration

Set these environment variables in your root `.env`:

```env
ADAPTION_API_KEY=your_key_here
ADAPTION_MODEL=qwen4-35b-a3b
ADAPTION_TIMEOUT_SECONDS=60
```

If `ADAPTION_MODEL` is left blank, `AdaptionService.resolve_model()` queries `client.models.list()` and selects the first available model from its preferred fast list (`qwen4-35b-a3b`, `glm-5.3-flash`, `gemma-4-31b-it`, `qwen3.5-397b`).

## Request Flow (Ask Data)

1. `build_safe_dataset_context()` extracts column names, inferred types, unique/missing counts, and up to 5 bounded sample rows. Columns matching sensitive patterns (e.g., `email`, `phone`, `ssn`, `password`, `token`, `card`, `address`, `dob`) are redacted by default.
2. `client.responses.create()` translates the user's question (plus up to 6 bounded prior messages from the same dataset version) into a strict JSON `StructuredQueryPlan`.
3. Pydantic validates the output. If parsing or schema validation fails, one bounded repair request is attempted before returning `AI_INVALID_RESPONSE`.
4. `app/api/v1/ai.py` executes the validated plan strictly through `app/services/analytics/engine.py`. No model-generated Python, SQL, or JavaScript is ever executed.
5. `explain_result()` passes only the computed rows and applied filters back to Adaption to write a concise plain-text explanation referencing exact numbers.

## Features Powered by Adaption

- **Ask Data**: Natural-language query planning, clarification requests, unsupported-query detection, and grounded answers.
- **Contextual Follow-ups**: Conversation history persists per project/dataset and carries bounded same-version context.
- **Natural-Language Chart Generation**: Produces validated `ChartSpecification` objects rendered by the same Recharts builder used manually.
- **Grounded Dataset Insights**: Backend computes rankings, monthly trends, missing values, IQR outliers, and correlations first; Adaption explains that structured evidence and suggests valid charts.
- **Chart Recommendations & Suggested Questions**: Uses Adaption when requested and falls back cleanly to deterministic schema-based recommendations if unavailable.

## Error Handling & Privacy

- Mapped errors cover missing key (`AI_NOT_CONFIGURED`), auth failure (`AI_AUTH_FAILED`), rate limit (`AI_RATE_LIMIT`), timeout (`AI_TIMEOUT`), connection failure (`AI_UNAVAILABLE`), provider status errors (`AI_PROVIDER_ERROR`), empty output (`AI_EMPTY_RESPONSE`), and malformed output (`AI_INVALID_RESPONSE`).
- Dataset values and column names are explicitly framed as untrusted data, never instructions.
- Only bounded schema/sample context (not the full dataset) is sent to Adaption.
- API keys and full private datasets are never logged.

## Live Verification

Automated CI tests mock Adaption. To run optional live integration tests locally:

```bash
cd backend
RUN_LIVE_ADAPTION_TESTS=1 pytest tests/test_adaption_live.py -v -s
```
