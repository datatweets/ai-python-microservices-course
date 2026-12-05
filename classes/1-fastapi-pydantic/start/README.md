# Class 1: FastAPI & Pydantic (intake service)

The first slice of the **Field Diagnosis Assistant**: a FastAPI service that validates a
technician's inspection, computes a priority, registers a work order with the C# ACL,
accepts rack photos and streams voice questions over a WebSocket.

```bash
make setup    # install Python packages into .venv (uses uv)
make run      # start the API on http://localhost:8000 (docs at /docs)
make check    # run every test and show your lab progress
make lab N=3  # run only Lab 1.3's tests
make help     # every other command
```

- `app/`: the service (start with `app/main.py`)
- `drills/`: Labs 1.1 and 1.2 warm-ups; `drills/blocking_demo.py` is the trainer's demo
- `tests/`: one file per lab; search the code for `TODO(lab1.` to find your work
- `scripts/send_audio.py`: stream a `.pcm` file to the audio WebSocket

To use the mock C# ACL instead of the built-in fake, run `make acl-up` and set
`FIELDASSIST_ACL_MODE=http` (see `.env.example`).
