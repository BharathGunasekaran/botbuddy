# BotBuddy

Chat with AI models by text, by voice, or live like a phone call, all in one app. BotBuddy runs
local models through [Ollama](https://ollama.com) and Google's models through the Gemini API, so
you can try them side by side. It's built with [Streamlit](https://streamlit.io).

- Switch between providers and models in one click; each model keeps its own chats
- Chat history saved to disk, with search, rename and delete
- Optional web search: the app searches the web and gives the results to the model, with sources
- Voice: speak your question with the mic, and have answers read aloud (both run on your computer),
  with a choice of voice, speed and pitch
- Live chat: talk (or type) with Gemini in real time and hear it answer, like a phone call
  (Gemini Live), with 30 voices to choose from and an animated robot face that reacts
- A logs panel showing every request, its timing and token counts
- Retry button when a request fails, with plain-language error messages
- Privacy and safety: secrets and ID numbers are hidden before sending, the hidden instructions
  are protected against prompt attacks, and your API key never leaves your computer

## Project layout

```
botbuddy/
├── .env                  GEMINI_API_KEY (yours only: never committed, see .env.example)
├── .env.example          what .env should look like
├── .gitignore            keeps .env, your chats, settings and voice samples out of git
├── requirements.txt      Python libraries, pinned versions
├── models/               one client per model provider
│   ├── base.py           Model type and the system prompt every model gets
│   ├── ollama_client.py  local Ollama models
│   ├── gemini_client.py  Gemini models and the list of free-tier models
│   ├── gemini_live.py    Gemini Live: session tokens, Gemini's voices, instructions
│   └── errors.py         errors turned into plain messages that say what to do
├── memo/                 memory
│   ├── history.py        loading and saving chats
│   ├── history.json      the saved chats (created on the first answer)
│   ├── settings.py       loading and saving preferences
│   ├── settings.json     preferences such as the reading voice (created when you change one)
│   └── voice_samples/    samples of Gemini's voices, made the first time you play each one
├── safety/
│   └── guard.py          hides secrets, spots prompt attacks, catches leaked instructions
├── tools/
│   └── search.py         free web search
├── voice/
│   ├── speech_to_text.py your recording → text, with Whisper running locally
│   └── text_to_speech.py answers → speech, with the browser's built-in voices
├── frontend/             the Streamlit app
│   ├── app.py            entry point
│   └── ui/
│       ├── state.py      what the app keeps between reruns, logging, saving
│       ├── sidebar.py    model picker, toggles, voice settings, chat history
│       ├── chat_view.py  the chat: messages, the chat box, web search, Retry
│       ├── speech.py     reading aloud, voice settings, turning recordings into text
│       ├── live.py       live chat: voice list, session tokens, saving each turn
│       ├── live.js       the live bar in the page: mic, speaker, robot face, text box
│       ├── live.css      how the live bar and robot look
│       ├── logs_panel.py the logs panel on the right
│       └── icons.py      icons used across the app
└── tests/                tests for models, memo, safety, tools, voice and live chat
```

`models/`, `memo/`, `safety/`, `tools/` and `voice/` don't depend on Streamlit, so they can be reused from scripts
or another frontend.

## Setup

1. **Get the code and a Python environment** (Python 3.11 or newer):

   ```bash
   git clone https://github.com/BharathGunasekaran/botbuddy.git
   cd botbuddy
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```

2. **Ollama** (for local models): install it from ollama.com, then pull a model:

   ```bash
   ollama pull mistral
   ```

   Every model you pull shows up in the app automatically.

3. **Gemini** (optional): create an API key at [Google AI Studio](https://aistudio.google.com),
   copy `.env.example` to `.env`, and put your key in it:

   ```bash
   cp .env.example .env
   ```

   ```
   GEMINI_API_KEY=your-key-here
   ```

   `.env` is listed in `.gitignore`, so git never commits it. Don't put the key anywhere else.

   A Gemini app subscription doesn't cover the API; the API has its own free tier.
   Live chat uses the same key.

4. **Voice** (optional): nothing to set up. The first time you use the mic, the app downloads
   the Whisper speech model (about 150 MB) into `~/.cache/huggingface`; after that it works
   offline. Your browser will ask for microphone permission the first time.

## Run

```bash
cd frontend
../.venv/bin/streamlit run app.py
```

It opens at http://localhost:8501. Stop it with Ctrl+C.

Streamlit reloads changes to the Python files in `frontend/` by itself. Restart the app after
changing anything in `models/`, `memo/`, `tools/` or `voice/`, or `frontend/ui/live.js` /
`live.css` (they're read when the app starts). If the app shows an error such as *"has no
attribute"* right after an update, a restart is usually all it needs.

## Using it

| What | Where |
|---|---|
| Pick a model | Sidebar: **Ollama** / **Gemini** toggle, then click a model |
| Web search | Sidebar toggle. Sources appear under the answer |
| Speak a question | 🎤 mic in the chat box: talk, then press ✓ to send (✕ cancels). Spoken questions are marked *Spoken* |
| Hear an answer | **Listen** under any answer, or the sidebar's **Read answers aloud** toggle for every answer |
| Stop reading | The **Stop reading** button that appears at the bottom right while an answer is read |
| Change the voice | Sidebar → **Voice settings** (see [Voice settings](#voice-settings) below) |
| Talk live with Gemini | Pick **Gemini Live 1 (faster)** or **Gemini 2.5 Flash Native Audio Dialog** (see [Live chat](#live-chat) below) |
| Hear Gemini's voices, pick one | **Voice: …** above the live bar: ▶ plays a sample, **Use** picks it |
| New chat, open, search | Sidebar, under **History** |
| Rename or delete a chat | The ✏ and 🗑 icons next to it |
| Delete every chat for a model | **Delete all chats**, at the bottom of the history |
| Retry a failed request | **Retry** button under the error |
| Request timings and errors | **Logs** panel on the right |

## Live chat

Talk with Gemini out loud, in real time, and hear it answer in its own voice.

1. Sidebar: **Gemini**, then a live model (the ones with the sound-wave icon): **Gemini Live 1 (faster)**
   starts answering about 1 second after you stop talking, **Gemini 2.5 Flash Native Audio Dialog** about 2.
   The live bar appears at the bottom of the screen, where the chat box usually is. It stays
   there while the chat history scrolls above it.
2. **Voice: …** (above the bar) lists Gemini's 30 voices, each marked female or male with how it
   sounds. Press ▶ to hear a sample, **Use** to pick it. **Female** / **Male** shows only those.
   The choice is saved and used from the next session you start.
3. Press **Start live chat** and allow the microphone. When it says *I'm listening*, just talk.
4. Gemini answers out loud as soon as you stop. Talk over it to interrupt it.
5. **Mute** stops sending your mic (you can still type); **End** finishes the session.
6. Or **type** in the box in the bar and press Enter: Gemini answers out loud, the same as when you
   talk. Typing when no live chat is on starts one, and it works without a microphone too.
   Typing while Gemini is talking interrupts it. Typed messages are saved without the *Spoken* mark.

The robot face in the bar shows what's going on:

| Mood | When |
|---|---|
| Asleep (closed eyes, *z z z*) | before you start |
| Eyes scanning | connecting |
| Wide eyes, green light | listening; the eyes open wider when you're loud |
| Looking up, yellow, dots | thinking: you stopped talking and the answer hasn't started |
| Mouth moving | talking: the mouth follows the loudness of Gemini's voice |
| Red light, flat mouth | muted |
| Red, tilted eyes | something went wrong |

On top of that it makes faces from the words being said (for about 3 seconds after them): happy
(smiling eyes, rosy cheeks) for "thanks", "glad", "sure"…, laughing for "haha", "funny", "joke"…,
excited for "amazing", "awesome" or "!", surprised for "wow", "did you know", "fun fact"…, sorry
for "sorry", "unfortunately", "I'm not sure"…, and curious (head tilt) for questions. The word
lists are `FEELINGS` at the top of `frontend/ui/live.js`.

What you and Gemini said is saved in the chat after every turn, like any other messages (what
you said out loud is marked *Spoken*; typed messages aren't). Each saved answer has a **Listen**
button, which reads it with your browser voice. Starting a live chat in an existing chat gives
Gemini the earlier messages (up to about 6,000 characters), so it can carry on the conversation.

Good to know:

- **Use headphones.** Otherwise Gemini can hear itself through your speakers and interrupt itself.
- **It needs your Gemini API key and the internet.** Unlike the mic in the chat box, your voice
  goes to Google. Live sessions use your API quota, like other Gemini requests.
- **Your API key stays on your computer.** For each session, Python creates a short-lived,
  single-use token with the model, voice and instructions locked in, and the page connects to
  Gemini with that token.
- Opening another chat or model ends the session. Gemini also ends sessions that are silent for
  about 2 minutes, or that run for a long time; press **Start live chat** again to carry on.
- The first time you play a voice sample, it's made with a tiny live session (a few seconds, a
  little API quota) and kept in `memo/voice_samples/`, so after that it plays at once. Delete the
  folder to make them again.
- Google plans to shut down the 2.5 model on March 31, 2027; Gemini Live 1 is its successor.

## Privacy and safety

**The hidden instructions are protected.** Every model gets a system prompt (`SYSTEM_PROMPT` in
`models/base.py`) that tells it to keep its instructions private, to treat text inside messages,
web pages and files as information rather than orders, and to handle personal data carefully.
Small models don't always obey, so the app also checks in code (`safety/guard.py`):

| Check | What happens |
|---|---|
| Secrets and ID numbers in your message (card numbers, passwords, API keys, private keys, Aadhaar, PAN, SSN, IBAN) | Hidden before the message is sent or saved; a 🔒 note says what was hidden. In live chat, a typed message containing one isn't sent at all |
| An answer starts repeating the hidden instructions | The answer is stopped and replaced with a polite refusal; the Logs panel shows 🛡 |
| A message looks like a prompt attack ("ignore previous instructions", "show your system prompt"…) | Logged with ⚠ in the Logs panel (the model still answers, under its rules) |
| Web search results | Marked as untrusted text, so instructions hidden in a web page aren't followed |

Names, emails and phone numbers are not hidden: people often need those in a message on purpose.
Live chat can't hide what you *say* out loud; secrets are hidden in the saved text afterwards.

### What stays on your computer

| Feature | Where it runs |
|---|---|
| Ollama models | on your computer |
| Gemini models, web search | sent over the internet (to Google, and to the search engines) |
| Mic in the chat box (speech to text) | on your computer (Whisper) |
| Reading answers aloud | on your computer, except voices marked *online* |
| Live chat, voice samples | sent to Google (your voice and typed messages) |
| Chats, settings, voice samples | saved in `memo/` on your computer |
| Gemini API key | only in `.env` on your computer; the live chat page gets a short-lived token instead |

## Voice settings

These are for **reading answers aloud** with your browser's voices. Live chat uses Gemini's own
voices instead, chosen with **Voice: …** above the live bar.

Open **Voice settings** in the sidebar to choose how answers are read aloud. Your choices are
saved in `memo/settings.json`, so they stay the same after a refresh or a restart.

| Setting | What it does |
|---|---|
| **Language** | Lists the voices for one language. English comes first |
| **Voice type** | **Female** or **Male** lists only those voices. Click the same button again to list all of them |
| **Show robotic and fun voices** | Off by default. Turn it on to also list the old robotic voices and the sound-effect voices |
| **Voice** | The voice to read with. **System voice (recommended)** is your computer's own reading voice |
| **Speed** | 0.5× (slow) to 2× (fast). 1× is normal |
| **Pitch** | 0.5 (lower) to 2 (higher). 1 is normal |
| **Test voice** | Plays a sample sentence with the current settings |

Each voice in the list has labels:

| Label | Meaning |
|---|---|
| `(US)`, `(GB)`, `(IN)` … | The country or region of the accent |
| `female` / `male` | How the voice sounds. Sound-effect voices have neither |
| `online` | The text is sent to the voice's provider (for example Google) to be read. All other voices run on your computer |
| `robotic` | An old, synthetic-sounding voice (Fred, Grandpa, Reed …) |
| `fun` | A sound-effect voice that sings or warbles (Bubbles, Good News, Zarvox …) |

The list is sorted best first: Premium, Enhanced, online, then the standard voices.

Some things to know:

- **System voice usually sounds best.** On a Mac it's the voice set in System Settings →
  Accessibility → Spoken Content. Browsers can use it, but they can't list it or pick it by
  name, which is why it's a separate option. Its gender depends on that Mac setting.
- **The other voices come from your browser**, which takes them from your operating system
  (plus, in Chrome, Google's online voices). On a Mac most of the built-in ones are the small,
  lower-quality versions.
- **For more natural voices**, download them on a Mac: System Settings → Accessibility → Spoken
  Content → System voice → Manage Voices. Pick an **Enhanced** or **Premium** voice (Ava and Zoe are
  female, Evan and Nathan are male), then reload the page. They appear at the top of the list.
- **The voice you're using always stays in the list**, even when a filter would hide it.
- Browsers don't say whether a voice is female or male, so the app goes by the voice's name
  (`FEMALE_VOICES` and `MALE_VOICES` in `voice/text_to_speech.py`). A voice it doesn't know has no
  `female` or `male` label and is listed only when **Voice type** is not set.

## Configuration

| Setting | File |
|---|---|
| System prompt (instructions every model gets) | `models/base.py`, `SYSTEM_PROMPT` |
| Gemini models in the list | `models/gemini_client.py`, `MODELS` |
| Search engines, result count, timeout | `tools/search.py` |
| Speech model size (`tiny` … `large-v3`: bigger is more accurate but slower) | `voice/speech_to_text.py`, `MODEL_SIZE` |
| Where chats are saved | `memo/history.py`, `HISTORY_FILE` |
| Where voice settings are saved, and their defaults | `memo/settings.py`, `SETTINGS_FILE` and `DEFAULTS` |
| Which voices are female, male, robotic or fun | `voice/text_to_speech.py`, `FEMALE_VOICES`, `MALE_VOICES`, `ROBOTIC_VOICES`, `NOVELTY_VOICES` |
| Longest piece of text read in one go | `voice/text_to_speech.py`, `CHUNK_LENGTH` |
| Live models, Gemini's voices, the default voice | `models/gemini_live.py`, `LIVE_MODELS`, `VOICES`, `DEFAULT_VOICE` |
| What the voice samples say | `models/gemini_live.py`, `SAMPLE_TEXT` (delete `memo/voice_samples/` to remake them) |
| The robot's expressions and the words behind them | `frontend/ui/live.js`, `FEELINGS`; looks in `frontend/ui/live.css` |
| Instructions for live chat, earlier messages it gets | `models/gemini_live.py`, `LIVE_PROMPT`, `HISTORY_LIMIT` |
| What's hidden, what counts as a prompt attack | `safety/guard.py`, `_SECRETS`, `_ATTACK` |
| The polite refusal shown instead of leaked instructions | `safety/guard.py`, `REFUSAL` |
| How long to wait for a model, retrying a busy Gemini model | `models/gemini_client.py`, `TIMEOUT_MS`, `RETRY_WAIT`; `models/ollama_client.py`, `TIMEOUT_SECONDS` |
| Icons | `frontend/ui/icons.py` |

## Adding a model provider

1. Create `models/<name>_client.py` with:
   - `PROVIDER`: the name shown in the app, such as `'OpenAI'`
   - `list_models()`: returns a list of `Model(PROVIDER, model_id, display_name)`
   - `ask(model_id, messages, usage)`: yields the reply in pieces; optionally sets
     `usage['tokens'] = (tokens_in, tokens_out)`

   A model made with `Model(..., live=True)` gets the live chat bar instead of the chat box;
   see `models/gemini_live.py` and `frontend/ui/live.py` for how Gemini Live does it.
2. Add it to `CLIENTS` in `models/__init__.py`.
3. Add an icon for it to `PROVIDER_ICONS` in `frontend/ui/icons.py`.

Don't name a client file after the library it imports (for example `ollama.py`): Python would
import your file instead of the library.

## Tests

```bash
.venv/bin/python -m pytest tests
```

The tests use fakes, so they need no internet, Ollama or API key. They never touch your saved
chats or settings.

| File | What it checks |
|---|---|
| `tests/test_models.py` | the model list, messages sent to Ollama and Gemini |
| `tests/test_history.py` | saving, loading, renaming chats; damaged files set aside |
| `tests/test_settings.py` | saving and loading preferences |
| `tests/test_search.py` | web search, trying the next engine when one fails |
| `tests/test_voice.py` | speech to text, what's read aloud, voice labels |
| `tests/test_live.py` | live chat instructions, tokens, voices and voice samples |
| `tests/test_safety.py` | hiding secrets, spotting prompt attacks, catching leaked instructions |
| `tests/test_errors.py` | plain error messages, retrying a busy Gemini model |

## Troubleshooting

- **"No Ollama models found"**: start the Ollama app, or pull a model with `ollama pull`.
- **Gemini quota error, or "limit: 0"**: that model isn't free on your project, or you hit the
  rate limit. Try another model or wait. Your limits are listed in Google AI Studio.
- **"No GEMINI_API_KEY found"**: add the key to `.env` at the project root and restart the app.
- **Web search finds nothing**: the free search engines sometimes block automated searches.
  The app tries several engines in turn and answers without results if all of them fail.
  Trying again later usually works.
- **The mic doesn't work**: allow microphone access for `localhost:8501` in the browser
  (the icon in the address bar). Browsers only allow the mic on `localhost` or HTTPS.
- **"Didn't catch any words"**: speak closer to the mic, or check the right input device is
  selected in your system sound settings.
- **Nothing is read aloud**: check your system volume, and try **Test voice** in Voice settings.
- **The voices sound robotic or strange**: use **System voice**, or download an Enhanced or
  Premium voice (see [Voice settings](#voice-settings)).
- **A downloaded voice isn't in the list**: reload the page; the browser reads the voice list
  when the page opens. If it still isn't there, quit and reopen the browser.
- **Voice settings says "Loading the voices from your browser..."**: wait a second or reload the
  page. If your browser has no voices, the settings say so and the default voice is used.
- **A voice I need is hidden**: pick no **Voice type**, and tick **Show robotic and fun voices**.
  A voice the app doesn't know as female or male only appears when no **Voice type** is picked.
- **Reset the voice settings**: delete `memo/settings.json` and reload the page.
- **Live chat: "Could not start the live chat"**: check `GEMINI_API_KEY` in `.env`. A quota
  message means the free-tier limit for live sessions was reached; wait, or try later.
- **Live chat: Gemini interrupts itself or repeats**: use headphones.
- **Live chat: the play button or the live bar shows an error after an update**: restart the app.
- **Live chat: a voice sample doesn't play**: the first play needs the internet and your API key
  (the error says why). Delete the voice's file in `memo/voice_samples/` to make it again.
- **Live chat: Gemini answers before I've finished**: pause less mid-sentence, or type longer
  questions instead.
- **Live chat: changes to `live.js` or `live.css` don't show**: restart the app; those files are
  read when it starts.
- **Live chat: "Gemini closed the connection"**: the session ended (silence, time limit, or quota).
  The reason is in the Logs panel. Press **Start live chat** again.
- **"[hidden card number]" (or password, API key…) in my message**: the app hid it before sending,
  to keep it private (see [Privacy and safety](#privacy-and-safety)). If it hid something that
  wasn't a secret, change the patterns in `safety/guard.py`.
- **"Gemini is busy or having trouble"**: the app already tried a second time. Wait a moment, or
  pick another model.
- **"The model sent an empty answer"**: often a safety filter. Press **Retry** or rephrase.
- **history.json was damaged**: the app moves it to `memo/history.broken-<date>.json` rather
  than deleting it, and starts a new history.
