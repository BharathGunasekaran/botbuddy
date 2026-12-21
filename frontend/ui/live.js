// Live chat panel: records the mic, talks to Gemini Live over a WebSocket, plays the answers,
// and sends the text of each turn back to Python (frontend/ui/live.py) to be saved.
//
// Streamlit calls this function again whenever the data from Python changes (for example when the
// session token arrives), so everything that must survive that is kept in one object per panel.

const MIC_RATE = 16000;           // Gemini wants 16 kHz, 16-bit mono PCM
const CHUNK = MIC_RATE / 10;      // send the mic every 100 ms

// Runs in the audio thread: turns the mic into 16 kHz 16-bit chunks, plus a loudness level
const WORKLET = `
class PcmCapture extends AudioWorkletProcessor {
  constructor() { super(); this.ratio = sampleRate / ${MIC_RATE}; this.pos = 0; this.acc = 0; this.cnt = 0;
                  this.buf = new Int16Array(${CHUNK}); this.n = 0; this.sum = 0; }
  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (!ch) return true;
    for (let i = 0; i < ch.length; i++) {
      this.acc += ch[i]; this.cnt++; this.pos++;
      if (this.pos < this.ratio) continue;
      this.pos -= this.ratio;
      const s = Math.max(-1, Math.min(1, this.acc / this.cnt)); this.acc = 0; this.cnt = 0;
      this.buf[this.n++] = s < 0 ? s * 0x8000 : s * 0x7fff; this.sum += s * s;
      if (this.n === this.buf.length) {
        this.port.postMessage({ pcm: this.buf.buffer, level: Math.sqrt(this.sum / this.n) }, [this.buf.buffer]);
        this.buf = new Int16Array(${CHUNK}); this.n = 0; this.sum = 0;
      }
    }
    return true;
  }
}
registerProcessor('pcm-capture', PcmCapture);
`;

// Facial expressions, guessed from the words being said (first match wins)
const FEELINGS = [
  ['laughing', /\b(ha(ha)+|hehe|lol|hilarious|funny|joke|laugh)/i],
  ['sorry', /\b(sorry|unfortunately|sadly|afraid|apolog|can't|cannot|unable|don't know|not sure)/i],
  ['surprised', /\b(wow|whoa|really\?|surpris|believe it or not|fun fact|did you know|incredible)/i],
  ['excited', /!|\b(amazing|awesome|fantastic|exciting|brilliant|great news|love)/i],
  ['happy', /\b(glad|happy|sure|of course|welcome|nice|hello|hi there|thanks|thank you|great|good)/i],
  ['curious', /\?/],
];
const FEEL_MS = 3000;  // how long an expression stays after the words that caused it

function feelingOf(text) {
  const recent = text.slice(-90);  // only the last few words count
  for (const [feeling, pattern] of FEELINGS) if (pattern.test(recent)) return feeling;
  return '';
}

// Typed messages go straight from this page to Gemini, so secrets are caught here
// (the same kinds as safety/guard.py hides in normal chat)
const SECRETS = [
  ['a private key', /-----BEGIN [A-Z ]*PRIVATE KEY-----/],
  ['an API key', /\b(AIza[0-9A-Za-z_\-]{35}|sk-(proj-|ant-)?[0-9A-Za-z_\-]{20,}|gh[pousr]_[0-9A-Za-z]{36,}|github_pat_[0-9A-Za-z_]{40,}|xox[abprs]-[0-9A-Za-z\-]{10,}|AKIA[0-9A-Z]{16})\b/],
  ['a password', /\b(password|passwd|pwd|passcode|pin)\b(\s+is)?\s*[:=]?\s*\S{3,}/i],
  ['an ID number', /\b[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}\b|\b[A-Z]{5}\d{4}[A-Z]\b|\b\d{3}-\d{2}-\d{4}\b/],
];
function secretIn(text) {
  for (const [kind, pattern] of SECRETS) if (pattern.test(text)) return kind;
  for (const m of text.match(/\b(?:\d[ -]?){12,18}\d\b/g) || []) {  // card numbers (Luhn check)
    const digits = m.replace(/\D/g, '').split('').map(Number).reverse();
    const sum = digits.reduce((t, d, i) => t + (i % 2 ? (d * 2 > 9 ? d * 2 - 9 : d * 2) : d), 0);
    if (sum % 10 === 0) return 'a card number';
  }
  return '';
}

const ICONS = {
  mic: '<svg viewBox="0 0 24 24"><path d="M12 14a3 3 0 0 0 3-3V5a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V21h2v-3.08A7 7 0 0 0 19 11h-2z"/></svg>',
  micOff: '<svg viewBox="0 0 24 24"><path d="M19 11h-1.7c0 .74-.16 1.43-.43 2.05l1.23 1.23A6.9 6.9 0 0 0 19 11zm-4.02.17L9 5.18V5a3 3 0 0 1 6 0v6l-.02.17zM4.27 3 3 4.27l6.01 6.01V11a3 3 0 0 0 4.06 2.8l1.66 1.66A5 5 0 0 1 7 11H5a7 7 0 0 0 6 6.92V21h2v-3.08a6.9 6.9 0 0 0 2.98-1.06L19.73 21 21 19.73 4.27 3z"/></svg>',
  send: '<svg viewBox="0 0 24 24"><path d="M3.4 20.4 21 12 3.4 3.6 3.4 10.2 15 12 3.4 13.8z"/></svg>',
  end: '<svg viewBox="0 0 24 24"><path d="M12 9c-1.6 0-3.15.25-4.6.72v3.1c0 .39-.23.74-.56.9-.98.49-1.87 1.12-2.66 1.85-.18.18-.43.28-.7.28-.28 0-.53-.11-.71-.29L.29 13.08A.96.96 0 0 1 0 12.37c0-.28.11-.53.29-.71C3.34 8.78 7.46 7 12 7s8.66 1.78 11.71 4.67c.18.18.29.43.29.71 0 .28-.11.53-.29.71l-2.48 2.48c-.18.18-.43.29-.71.29-.27 0-.52-.11-.7-.28a11.3 11.3 0 0 0-2.67-1.85.99.99 0 0 1-.56-.9v-3.1C15.15 9.25 13.6 9 12 9z"/></svg>',
};

export default function (component) {
  const root = component.parentElement;
  if (!root.__live) root.__live = createPanel(root);
  root.__live.update(component);
  return () => root.__live && root.__live.destroy();
}

function createPanel(root) {
  const el = document.createElement('div');
  el.className = 'live';
  el.innerHTML = `
    <div class="bot" data-mood="idle">
      <div class="antenna"><span class="bulb"></span></div>
      <div class="head">
        <span class="ear left"></span><span class="ear right"></span>
        <div class="screen">
          <div class="eyes"><span class="eye"><i></i></span><span class="eye"><i></i></span></div>
          <span class="cheek left"></span><span class="cheek right"></span>
          <div class="mouth"></div>
          <div class="zzz"><b>z</b><b>z</b><b>z</b></div>
          <div class="dots"><b></b><b></b><b></b></div>
        </div>
      </div>
    </div>
    <div class="info">
      <div class="status-row"><span class="status">Hi! Press <b>Start live chat</b> and talk to me.</span><span class="timer"></span></div>
      <div class="transcript"><p class="you"></p><p class="gemini"></p></div>
      <form class="type">
        <input type="text" placeholder="Or type a message... (Enter to send)" autocomplete="off" maxlength="2000">
        <button type="submit" title="Send">${ICONS.send}</button>
      </form>
      <div class="hint">Use headphones so I don't hear myself. Talk or type over me to interrupt.</div>
    </div>
    <div class="buttons">
      <button class="start primary">${ICONS.mic}<span>Start live chat</span></button>
      <button class="mute" hidden>${ICONS.micOff}<span>Mute</span></button>
      <button class="end danger" hidden>${ICONS.end}<span>End</span></button>
    </div>`;
  root.appendChild(el);
  const $ = (sel) => el.querySelector(sel);
  const bot = $('.bot');

  const L = {
    component: null, data: {}, phase: 'idle', usedTokens: new Set(), shownError: null,
    ws: null, micCtx: null, playCtx: null, analyser: null, stream: null, node: null,
    pendingText: '', typed: false,
    muted: false, playAt: 0, sources: new Set(), level: 0, loudAt: 0, error: false, feel: '', feelAt: 0,
    session: null, turns: [], current: { user: '', model: '' }, usage: null, startedAt: 0, endedByUser: false,
  };

  // ---- what the panel shows ----
  function setPhase(phase, text, isError) {
    L.phase = phase;
    if (text !== undefined) {
      $('.status').textContent = text;
      $('.status').classList.toggle('error', !!isError);
      L.error = !!isError;
    }
    const on = phase !== 'idle';
    $('.start').hidden = on;
    $('.mute').hidden = !on || phase === 'connecting' || !L.stream;
    $('.end').hidden = !on;
  }
  function showTranscript() {
    const { user, model } = L.current;
    $('.you').textContent = user ? `You: ${user}` : '';
    $('.gemini').textContent = model ? `Gemini: ${model}` : '';
    const t = $('.transcript'); t.scrollTop = t.scrollHeight;
  }

  // What the status says while it's waiting for you
  function readyText() {
    if (!L.stream) return 'No microphone, so type to me.';
    return L.muted ? "Muted. I can't hear you. You can still type." : "I'm listening.";
  }

  // The robot's mood follows what's happening
  function mood() {
    if (L.phase === 'idle') return L.error ? 'sad' : 'idle';
    if (L.phase === 'connecting') return 'connecting';
    if (L.phase === 'speaking') return 'speaking';
    if (L.muted) return 'muted';
    // You said something and went quiet, and no answer yet: it's thinking
    if (L.current.user && !L.current.model && Date.now() - L.loudAt > 1200) return 'thinking';
    return 'listening';
  }

  // Blinks now and then, and glances around a little
  let blinkTimer, glanceTimer;
  const blink = () => {
    bot.classList.add('blink');
    setTimeout(() => bot.classList.remove('blink'), 140);
    blinkTimer = setTimeout(blink, 2200 + Math.random() * 3800);
  };
  const glance = () => {
    const x = L.phase === 'listening' || L.phase === 'speaking' ? (Math.random() - 0.5) * 6 : 0;
    bot.style.setProperty('--look-x', `${x.toFixed(1)}px`);
    glanceTimer = setTimeout(glance, 1500 + Math.random() * 2500);
  };
  blinkTimer = setTimeout(blink, 1500);
  glanceTimer = setTimeout(glance, 2000);

  // Every frame: the mouth moves with Gemini's voice, the eyes widen with yours
  const samples = new Float32Array(1024);
  let frame, mouth = 0;
  const draw = () => {
    const m = mood(), was = bot.dataset.mood;
    const face = m !== 'idle' && m !== 'sad' && m !== 'connecting' && Date.now() - L.feelAt < FEEL_MS ? L.feel : '';
    if ((bot.dataset.feel || '') !== face) bot.dataset.feel = face;
    if (was !== m) {
      bot.dataset.mood = m;
      if (m === 'thinking') $('.status').textContent = 'Thinking...';
      else if (was === 'thinking' && m === 'listening') $('.status').textContent = readyText();
    }
    let voice = 0;
    if (L.analyser && L.sources.size) {
      L.analyser.getFloatTimeDomainData(samples);
      let sum = 0;
      for (let i = 0; i < samples.length; i++) sum += samples[i] * samples[i];
      voice = Math.min(1, Math.sqrt(sum / samples.length) * 6);
    }
    mouth += (voice - mouth) * 0.45;  // smooth it so the mouth doesn't flicker
    bot.style.setProperty('--mouth', mouth.toFixed(3));
    const ear = m === 'listening' ? Math.min(1, L.level * 14) : 0;
    if (L.level > 0.01) L.loudAt = Date.now();
    bot.style.setProperty('--hear', ear.toFixed(3));
    if (L.startedAt && L.phase !== 'idle') {
      const s = Math.floor((Date.now() - L.startedAt) / 1000);
      $('.timer').textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
    }
    frame = requestAnimationFrame(draw);
  };
  frame = requestAnimationFrame(draw);

  // ---- buttons ----
  $('.start').onclick = async () => {
    // Audio can only start after a click, so the speaker and mic are set up here
    try {
      L.playCtx = new AudioContext();
      await L.playCtx.resume();
      L.analyser = L.playCtx.createAnalyser();
      L.analyser.fftSize = 1024;
      L.analyser.connect(L.playCtx.destination);
      setPhase('connecting', 'Waking up... allow the microphone.');
    } catch (e) {
      stopAudio();
      setPhase('idle', `Can't play sound here: ${e.message}`, true);
      return;
    }
    try {
      L.stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
    } catch (e) {
      if (!L.pendingText) {  // talking needs the mic; typing doesn't
        stopAudio();
        setPhase('idle', `The microphone isn't available: ${e.message}. Allow it in the address bar, or type instead.`, true);
        return;
      }
      L.stream = null;
    }
    setPhase('connecting', 'Connecting...');
    L.current = { user: '', model: '' }; showTranscript();
    L.component.setTriggerValue('start', { at: Date.now() });  // Python answers with a session token
  };

  // Typing: sent to Gemini as a message, and it answers out loud. Starts a live chat if none is on.
  $('.type').onsubmit = (event) => {
    event.preventDefault();
    const input = $('.type input');
    const text = input.value.trim();
    if (!text) return;
    const secret = secretIn(text);
    if (secret) {
      setPhase(L.phase, `That looks like ${secret}, so I didn't send it. Keep it private!`, true);
      return;
    }
    input.value = '';
    if (L.phase === 'idle') {
      L.pendingText = text;
      $('.start').onclick();
    } else if (L.startedAt) {
      sendText(text);
    } else {
      L.pendingText = text;  // still connecting: sent as soon as it's ready
    }
  };
  function sendText(text) {
    if (L.sources.size) { stopPlayback(); endTurn(true); }  // typing over Gemini interrupts it
    else endTurn(false);  // anything said so far is its own turn
    L.current = { user: text, model: '' }; L.typed = true; L.loudAt = 0;
    showTranscript();
    feel(text, false);
    send({ realtimeInput: { text } });
  }
  $('.mute').onclick = () => {
    L.muted = !L.muted;
    $('.mute span').textContent = L.muted ? 'Unmute' : 'Mute';
    $('.mute').classList.toggle('active', L.muted);
    if (L.muted) send({ realtimeInput: { audioStreamEnd: true } });
    if (L.phase === 'listening') setPhase('listening', readyText());
  };
  $('.end').onclick = () => { L.endedByUser = true; finish('Live chat ended.'); };

  // ---- connecting ----
  function connect(token) {
    L.usedTokens.add(token.name);
    L.session = `${Date.now()}`; L.turns = []; L.endedByUser = false; L.muted = false;
    $('.mute span').textContent = 'Mute'; $('.mute').classList.remove('active');
    const ws = new WebSocket(`${L.data.url}?access_token=${encodeURIComponent(token.name)}`);
    ws.binaryType = 'arraybuffer';
    L.ws = ws;
    ws.onopen = () => ws.send(JSON.stringify({ setup: { model: `models/${token.model}` } }));
    ws.onmessage = (event) => {
      const text = typeof event.data === 'string' ? event.data : new TextDecoder().decode(event.data);
      let msg;
      try { msg = JSON.parse(text); } catch (e) { return; }
      onMessage(msg);
    };
    ws.onerror = () => {};
    ws.onclose = (event) => {
      if (L.ws !== ws) return;
      L.ws = null;
      if (L.phase === 'idle') return;
      const why = event.reason ? `: ${event.reason}` : ` (code ${event.code})`;
      const problem = L.endedByUser ? null : `Gemini closed the connection${why}`;
      if (problem) L.component.setTriggerValue('problem', { text: problem, at: Date.now() });
      finish(problem ? `${problem}. Press Start to talk again.` : 'Live chat ended.', !!problem);
    };
  }

  async function startMic() {
    if (!L.stream) return;  // started by typing, without a mic
    L.micCtx = new AudioContext();
    const url = URL.createObjectURL(new Blob([WORKLET], { type: 'application/javascript' }));
    await L.micCtx.audioWorklet.addModule(url);
    URL.revokeObjectURL(url);
    const source = L.micCtx.createMediaStreamSource(L.stream);
    L.node = new AudioWorkletNode(L.micCtx, 'pcm-capture');
    L.node.port.onmessage = ({ data }) => {
      L.level = data.level;
      if (!L.muted) send({ realtimeInput: { audio: { data: toBase64(data.pcm), mimeType: `audio/pcm;rate=${MIC_RATE}` } } });
    };
    source.connect(L.node);
  }

  function onMessage(msg) {
    if (msg.setupComplete) {
      L.startedAt = Date.now();
      startMic().then(
        () => {
          setPhase('listening', L.stream ? "I'm listening. Say something!" : 'No microphone, so type to me.');
          if (L.pendingText) { const text = L.pendingText; L.pendingText = ''; sendText(text); }
        },
        (e) => finish(`Couldn't start the microphone: ${e.message}`, true),
      );
      return;
    }
    if (msg.usageMetadata) L.usage = msg.usageMetadata;
    if (msg.goAway) setPhase(L.phase, 'Gemini will end this session soon. Start a new one to keep talking.');
    const sc = msg.serverContent;
    if (!sc) return;
    if (sc.inputTranscription && sc.inputTranscription.text) {
      if (L.typed && L.current.model) endTurn(false);
      L.current.user += sc.inputTranscription.text; L.typed = L.typed && !L.current.user.trim(); showTranscript();
      feel(L.current.user, false);  // reacts to what you say, too (a "thank you" makes it smile)
    }
    if (sc.outputTranscription && sc.outputTranscription.text) {
      L.current.model += sc.outputTranscription.text; showTranscript();
      feel(L.current.model, true);
    }
    for (const part of (sc.modelTurn && sc.modelTurn.parts) || []) {
      if (part.inlineData && part.inlineData.data) play(part.inlineData.data, part.inlineData.mimeType);
    }
    if (sc.interrupted) {
      stopPlayback();
      endTurn(true);
    }
    if (sc.turnComplete) endTurn(false);
  }

  // Sets the face's expression from the words; Gemini's own words can change it any time,
  // yours only light it up when it isn't already showing something
  function feel(text, own) {
    const f = feelingOf(text);
    if (!f || f === 'curious' && !own) return;
    if (!own && L.feel && Date.now() - L.feelAt < FEEL_MS) return;
    L.feel = f; L.feelAt = Date.now();
  }

  // A turn is over: send its text to Python to be saved
  function endTurn(interrupted) {
    const user = L.current.user.trim(), model = L.current.model.trim();
    if (!user && !model) return;
    const u = L.usage || {};
    L.turns.push({ user, model, interrupted, typed: L.typed, tokens: [u.promptTokenCount ?? '?', u.responseTokenCount ?? '?'] });
    L.current = { user: '', model: '' }; L.usage = null; L.typed = false;
    showTranscript();  // the turn is now saved in the chat above the panel
    L.component.setStateValue('turns', { session: L.session, turns: L.turns });
  }

  // ---- Gemini's voice ----
  function play(b64, mimeType) {
    const rate = Number(((mimeType || '').match(/rate=(\d+)/) || [])[1] || 24000);
    const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    const pcm = new Int16Array(bytes.buffer, 0, bytes.length >> 1);
    if (!pcm.length || !L.playCtx) return;
    const buffer = L.playCtx.createBuffer(1, pcm.length, rate);
    const out = buffer.getChannelData(0);
    for (let i = 0; i < pcm.length; i++) out[i] = pcm[i] / 0x8000;
    const src = L.playCtx.createBufferSource();
    src.buffer = buffer;
    src.connect(L.analyser);
    const at = Math.max(L.playCtx.currentTime + 0.05, L.playAt);
    src.start(at);
    L.playAt = at + buffer.duration;
    L.sources.add(src);
    if (L.phase === 'listening') setPhase('speaking', 'Talking... talk over me to interrupt.');
    src.onended = () => {
      L.sources.delete(src);
      if (!L.sources.size && L.phase === 'speaking') {
        setPhase('listening', readyText());
      }
    };
  }
  function stopPlayback() {
    for (const src of L.sources) { try { src.stop(); } catch (e) {} }
    L.sources.clear();
    L.playAt = 0;
    if (L.phase === 'speaking') setPhase('listening', readyText());
  }

  // ---- ending ----
  function stopAudio() {
    stopPlayback();
    if (L.node) { L.node.port.onmessage = null; L.node.disconnect(); L.node = null; }
    if (L.stream) { L.stream.getTracks().forEach((t) => t.stop()); L.stream = null; }
    if (L.micCtx) { L.micCtx.close(); L.micCtx = null; }
    if (L.playCtx) { L.playCtx.close(); L.playCtx = null; L.analyser = null; }
    L.level = 0;
  }
  function finish(text, isError) {
    const wasRunning = L.startedAt > 0;
    endTurn(true);  // keep whatever was said in an unfinished turn
    const ws = L.ws; L.ws = null;
    if (ws && ws.readyState <= 1) ws.close();
    stopAudio();
    if (wasRunning) L.component.setTriggerValue('ended', { seconds: (Date.now() - L.startedAt) / 1000, at: Date.now() });
    L.startedAt = 0; L.pendingText = '';
    $('.timer').textContent = '';
    L.current = { user: '', model: '' }; showTranscript();
    setPhase('idle', text, isError);
  }
  function send(message) {
    if (L.ws && L.ws.readyState === 1 && L.startedAt) L.ws.send(JSON.stringify(message));
  }

  return {
    // Called with each new set of data from Python
    update(component) {
      const before = L.data;
      L.component = component;
      L.data = component.data || {};
      const { token, error } = L.data;
      if (before.chat && L.data.chat !== before.chat && L.phase !== 'idle') {
        L.endedByUser = true; finish('Live chat ended: you opened another chat.');
      }
      if (error && error.at !== L.shownError) {
        L.shownError = error.at;
        if (L.phase === 'connecting') { stopAudio(); setPhase('idle', error.text, true); }
      }
      if (token && L.phase === 'connecting' && !L.usedTokens.has(token.name)) connect(token);
    },
    destroy() {
      cancelAnimationFrame(frame); clearTimeout(blinkTimer); clearTimeout(glanceTimer);
      L.endedByUser = true;
      if (L.phase !== 'idle') finish('');
      el.remove();
      delete root.__live;
    },
  };
}

function toBase64(buffer) {
  const bytes = new Uint8Array(buffer);
  let s = '';
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(s);
}
