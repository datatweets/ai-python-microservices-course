# Lesson 3.1: Models, prompts, LCEL and structured output

> **In this lesson** you'll learn LangChain's four building blocks (a chat model, a prompt template, a chain, structured output) and the three model modes we use all day.
> **Time:** 10 min read + 5 min try-it · **You need:** the Day 3 starter set up (`make setup`)

## Why this matters

Today the Field Diagnosis Assistant starts to *answer*. A technician asks "the fan stopped, what do I check first?", and the service asks Gemini for cited steps. Calling a model is easy. The hard part is all the work around the call: building the prompt, parsing the reply, testing it without paying, and changing the model without rewriting the app. **LangChain** is a Python library that gives you standard parts for that work, so every step looks the same.

## The idea

An **LLM** (large language model) is a model that reads text and writes text. Gemini is one. A **chat model** is an LLM you talk to with a list of **messages**: a `system` message (the rules) and `human` messages (the question). It answers with an `AIMessage`.

### Block 1: the chat model

In LangChain every chat model extends `BaseChatModel`. `ChatGoogleGenerativeAI` (from `langchain-google-genai`) is the Gemini one. Our app never builds a model itself. It asks the factory, `app/services/llm.py`, which reads `FIELDASSIST_LLM_PROVIDER`:

| Mode | Class | What answers | Cost |
| --- | --- | --- | --- |
| `recorded` (the default) | `RecordedChatModel` | real Gemini answers, recorded once and replayed from `data/recordings/rag/` | free |
| `fake` | `FakeDiagnosisLLM` | a deterministic stand-in that copies sentences from the sources | free |
| `gemini` | `GeminiChatModel` | live `gemini-3.5-flash-lite`, with a 20 s timeout, at most 1024 output tokens and one retry | money (about $0.001 an answer) |

All three are `BaseChatModel`s, so the chains you write never change between modes. Lesson 3.3 explains how a **recording** works.

### Block 2: the prompt template

A **prompt template** is the fixed text of a prompt with `{placeholders}`. `ChatPromptTemplate.from_messages([...])` makes one. Invoking it with a dict fills the gaps and returns the messages. Our templates live in `app/rag/prompts.py` and are given code.

### Block 3: the chain (LCEL)

**LCEL** (LangChain Expression Language) joins steps with `|`. The output of one step is the input of the next:

```text
SUMMARY_PROMPT  |  llm        |  StrOutputParser()
dict  ->  messages  ->  AIMessage  ->  str
```

Every step is a **Runnable**: an object with `.invoke(input)`, plus `.batch([...])` and `.stream(...)` for free. A prompt, a model, a parser, a retriever and a whole chain are all Runnables, so a chain can be a step in a bigger chain. An **output parser** is the last step that turns the model's message into something useful. `StrOutputParser()` just takes the text out.

**How `|` works.** When one side of `|` is a Runnable, LangChain **coerces** the other side into a Runnable too (turns it into one for you). A plain dict becomes a `RunnableParallel`: it runs every value on the same input and returns a dict of the results. A plain function (or lambda) becomes a `RunnableLambda`. So in Lab 3.2, `{"request": ..., "query": ...} | next_step` works, and so does `itemgetter("docs") | RunnableLambda(screen_documents)`. `RunnablePassthrough.assign(evidence=...)` coerces its value the same way, so `evidence=lambda x: screen_documents(x["docs"])` gives exactly the same result.

> **Coming from C#:** `|` is operator overloading, like `public static Chain operator |(Runnable a, Runnable b)`. Python calls `a.__or__(b)` first; if `a` doesn't know how (a dict or a function doesn't), it tries `b.__ror__(a)` on the right-hand side. A Runnable implements both, and wraps the other side.
> **Where it breaks:** Coercion needs at least one Runnable in each `|`. `{"a": 1} | {"b": 2}` is a plain dict merge (Python 3.9+), and `f | g` with two plain functions raises `TypeError: unsupported operand type(s) for |: 'function' and 'function'`. Wrap one side: `RunnableLambda(f) | g`.

### Block 4: structured output

Free text is hard to use in code. **Structured output** asks the model to answer in a fixed JSON shape and parses it into a Pydantic model. `llm.with_structured_output(TriageHint)` sends `TriageHint`'s JSON schema to the model and returns a Runnable whose output is a `TriageHint` object. It includes its own parser, so there's no separate parser step.

> **Coming from C#:** A chain reads like a LINQ query or an ASP.NET Core middleware pipeline: small steps, composed in order. A Runnable is like an `IRunnable<TIn, TOut>` interface with `Invoke`, and `BaseChatModel` is LangChain's version of `IChatClient` in Microsoft.Extensions.AI. `with_structured_output(TriageHint)` is like sending a JSON schema and then calling `JsonSerializer.Deserialize<TriageHint>()` on the reply.
> **Where it breaks:** Nothing checks the types between the steps when you build the chain. Steps pass plain dicts, and a wrong key fails only at run time, with an error like `Input to ChatPromptTemplate is missing variables {'model', ...}`. Tests catch it, not the compiler.

## See it

After Lab 3.1, Steps 1 and 2, run this as `scratch.py` in `start/` (`uv run python scratch.py`):

```python
from app.rag.chains import build_summary_chain, build_triage_chain, triage_inputs
from app.rag.prompts import SUMMARY_PROMPT
from app.services.fake_llm import FakeDiagnosisLLM

llm = FakeDiagnosisLLM()
messages = SUMMARY_PROMPT.invoke({"text": "Fan 2 was not spinning. Replaced it."})
print([m.type for m in messages.to_messages()])
summary = build_summary_chain(llm).invoke({"text": "Fan 2 was not spinning. Replaced it."})
print(repr(summary))
hint = build_triage_chain(llm).invoke(triage_inputs("SLR5500", ["Reference LED off"]))
print(type(hint).__name__, hint.likely_alarm, "|", hint.component)
print(hint.model_dump_json(by_alias=True))
print(llm.calls)
```

```text
['system', 'human']
'Fan 2 was not spinning.'
TriageHint REF_LOSS | REF jack and site reference
{"likelyAlarm":"REF_LOSS","component":"REF jack and site reference","reason":"The symptoms mention 'reference'."}
2
```

- The template turned one dict into two messages, `system` and `human`.
- The summary chain returned a plain `str`, thanks to `StrOutputParser()`.
- The triage chain returned a real `TriageHint` object, not text. Its JSON uses camelCase aliases, like every model in this course.
- `llm.calls` counts the model calls: one per chain run.

## Try it

1. Leave out the parser: `(SUMMARY_PROMPT | llm).invoke({"text": "..."})`. You get an `AIMessage`. Print its `.content` and its `.usage_metadata` (`{'input_tokens': 53, 'output_tokens': 5, 'total_tokens': 58}` for the note above).
2. Call `build_summary_chain(llm).batch([{"text": "The fan was replaced today."}, {"text": "The jumper was wet inside."}])`. You get a list of two summaries: every Runnable can do a batch.
3. Open `app/models/diagnosis.py` and read `TriageHint`. The `description=` of each field goes into the schema the model sees, so it's part of the prompt too.

## Watch out

- **Building a model inside your function.** Use the `llm` argument. Then tests pass the fake and the app passes Gemini, with no change to your code.
- **The wrong order.** `llm.with_structured_output(TriageHint) | TRIAGE_PROMPT` fails with `Invalid input type <class 'dict'>. Must be a PromptValue, str, or list of BaseMessages.` The prompt comes first.
- **Adding a parser after `with_structured_output`.** It already parses. Its output is a `TriageHint`, not a message.
- **Editing a prompt "just a little".** A changed prompt has a new recording key, so `recorded` mode misses and the fake answers instead (Lesson 3.3). Prompts are given code today for that reason.

## Recap

- A chat model takes messages and returns an `AIMessage`. Ours come from one factory, in `fake`, `recorded` or `gemini` mode.
- A prompt template turns a dict into messages.
- LCEL joins Runnables with `|`. Every Runnable has `.invoke()`, `.batch()` and `.stream()`.
- `with_structured_output(Model)` gives you a Pydantic object instead of text.

**Next:** [Lesson 3.2: Chunking and embeddings the LangChain way](02-chunking-and-embeddings.md)
