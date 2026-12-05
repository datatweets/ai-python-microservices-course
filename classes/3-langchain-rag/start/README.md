# Class 3: LLM orchestration (LangChain + Gemini RAG)

The third slice of the **Field Diagnosis Assistant**. Class 1's intake service and
Class 2's knowledge index, plus `POST /api/v1/diagnose`: a LangChain RAG chain that
shapes the question, retrieves evidence from pgvector, asks Gemini for structured,
cited steps, checks the answer with guardrails, and declines when the evidence is weak.

```bash
make setup                    # install Python packages into .venv (uses uv)
make check                    # run every test and show your lab progress (Docker for db tests)
make lab N=2                  # run only Lab 3.2's tests
make db-up                    # start Postgres + pgvector on localhost:5432
make index                    # load the shipped chunks and vectors (no API calls)
make run                      # start the API on http://localhost:8000 (docs at /docs)
make eval                     # golden-set report: answerable, abstention, injection, tokens, cost
make help                     # every other command
```

Ask a question once the index is built (this one has a shipped recording):

```bash
curl -s localhost:8000/api/v1/diagnose -H 'Content-Type: application/json' -d '{
  "model": "RX-200",
  "question": "What torque should I use on the fan mounting screws when I replace the RX-200 PA fan?"
}'
```

- `app/rag/chains.py`, `app/rag/splitting.py`: first chains and splitters (Lab 3.1)
- `app/rag/pipeline.py`, `app/api/diagnose.py`: the RAG chain and the endpoint (Lab 3.2)
- `app/rag/guardrails.py`: citations, abstention, injection, unsupported claims (Lab 3.3)
- `app/eval/rag_eval.py`: the eval harness behind `make eval` (Lab 3.4)
- Given: `app/models/diagnosis.py`, `app/services/llm.py` (the factory and Gemini),
  `app/services/fake_llm.py`, `app/services/recordings.py`, `app/rag/retriever.py`,
  `app/rag/prompts.py`, `app/services/rag.py` (guardrail order, response)

Search the code for `TODO(lab3.` to find your work. Classes 1 and 2 are complete here.

**The model costs nothing by default.** `FIELDASSIST_LLM_PROVIDER=recorded` replays real
Gemini answers from `data/recordings/rag/`, keyed by a hash of the model id and the full
prompt. A prompt with no recording is answered by the fake model, and the response
says `"recording-miss: answered by fake model"`. `fake` uses `FakeDiagnosisLLM` only.
`gemini` makes live calls (timeout 20 s, at most 512 output tokens, one retry): that is
the "Go live" step, and it needs `FIELDASSIST_GOOGLE_API_KEY`.
