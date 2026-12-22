# Day 3: LLM orchestration (LangChain + Gemini RAG)

The third slice of the **Field Diagnosis Assistant**. Day 1's intake service and
Day 2's knowledge index, plus `POST /api/v1/diagnose`: a LangChain RAG chain that
shapes the question, retrieves evidence from pgvector, asks Gemini for structured,
cited steps, checks the answer with guardrails, and declines when the evidence is weak.

```bash
make setup                    # install Python packages into .venv (uses uv)
make check                    # run every test and show your lab progress (Docker for db tests)
make lab N=2                  # run only Lab 3.2's tests
make db-up                    # start Postgres + pgvector (pgvector:5432 on the course network)
make index                    # load the shipped chunks and vectors (no API calls)
make run                      # start the API on http://localhost:8000 (docs at /docs)
make eval                     # golden-set report: answerable, abstention, injection, tokens, cost
make help                     # every other command
```

Ask a question once the index is built (this one has a shipped recording):

```bash
curl -s localhost:8000/api/v1/diagnose -H 'Content-Type: application/json' -d '{
  "model": "SLR5500",
  "question": "What is the receiver sensitivity of the SLR 5500?"
}'
```

- `app/rag/chains.py`, `app/rag/splitting.py`: first chains and splitters (Lab 3.1)
- `app/rag/pipeline.py`, `app/api/diagnose.py`: the RAG chain and the endpoint (Lab 3.2)
- `app/rag/guardrails.py`: citations, abstention, injection, unsupported claims (Lab 3.3)
- `app/eval/rag_eval.py`: the eval harness behind `make eval` (Lab 3.4)
- Given: `app/models/diagnosis.py`, `app/services/llm.py` (the factory and Gemini),
  `app/services/fake_llm.py`, `app/services/recordings.py`, `app/rag/retriever.py`,
  `app/rag/prompts.py`, `app/services/rag.py` (guardrail order, response)

Search the code for `TODO(lab3.` to find your work. Days 1 and 2 are complete here.

**The model costs nothing by default.** `FIELDASSIST_LLM_PROVIDER=recorded` replays real
Gemini answers from `data/recordings/rag/`, keyed by a hash of the model id and the full
prompt. A prompt with no recording is answered by the fake model, and the response
says `"recording-miss: answered by fake model"`. `fake` uses `FakeDiagnosisLLM` only.
`gemini` makes live calls (timeout 20 s, at most 1024 output tokens, one retry, at most
$0.50 per run): that is the "Try it live" step at the end of the day, and it needs the key
the trainer gives you in `FIELDASSIST_GOOGLE_API_KEY`, in `.env` only.
