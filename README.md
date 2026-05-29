# minimal-cua

A minimal computer-use agent in ~120 lines of Python. It screenshots your screen,
asks Claude what to do next, and executes the action with `pyautogui` — looping until
the task is done.

## How it works

The loop in `agent.py`:

1. **Capture** — grabs the full screen with `mss` and PNG-encodes it as base64.
2. **Prompt** — sends the screenshot plus the task to the Claude API. The system prompt
   tells the model the screen dimensions and the available actions, and asks it to reply
   with a plan and a single next command as JSON.
3. **Parse & validate** — the JSON reply is validated against `pydantic` models. The
   `command` is a discriminated union of four actions:
   - `click` — click at `(x, y)`
   - `type` — type a string
   - `scroll` — scroll `up` or `down`
   - `done` — task complete
   Click coordinates are bounds-checked against the screen size.
4. **Execute** — the action is dispatched to `pyautogui`, then the loop takes a fresh
   screenshot and repeats (up to 50 steps).

### Notes

- **One screenshot in context.** Before each request, images from all but the latest user
  turn are stripped out, so the model always sees exactly one (current) screenshot. This
  keeps token usage flat over a long task. The model is told prior screenshots are not
  retained, so its plan describes what it currently sees.
- **Self-correction.** On invalid JSON, a schema-validation failure, or out-of-bounds
  coordinates, the error is fed back to the model and it retries *without* advancing the
  step counter or taking a new screenshot.

## Setup

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
```

On macOS, grant your terminal **Screen Recording** and **Accessibility** permissions
(System Settings → Privacy & Security) so screen capture and input control work.

## Usage

```bash
python agent.py "open the calculator and compute 12 * 34"
```

## ⚠️ Warning

This agent moves your mouse and types on your real machine, driven by a model with no
sandbox. Watch it run, keep the task narrow, and be ready to take over. Move the mouse to
a screen corner to trigger pyautogui's failsafe abort.

## Requirements

Python 3.9+, an Anthropic API key, and a desktop session (it controls the active display).
