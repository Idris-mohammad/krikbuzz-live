"use strict";
const MATCH = "demo";
const API = `/api/matches/${MATCH}`;
const $ = (id) => document.getElementById(id);

let teams = ["", ""];
let balls = [];          // balls of the current game, oldest first
let lastSeq = 0;
let delay = 1000;        // wait before reconnecting; doubles each failure
let overKey = "";
let open = null;         // the over that can still be predicted
let watchdog;
const picks = {};        // over -> my guess
let signingUp = false;
let session = load();

function load() {
  try { return JSON.parse(localStorage.getItem("session")); } catch { return null; }
}
function store(value) {
  session = value;
  try { localStorage.setItem("session", JSON.stringify(value)); } catch {}
  $("account").textContent = value ? `Log out ${value.user.name}` : "Log in";
}

// Every request goes through here. User text is only ever set with textContent.
async function api(path, body) {
  const headers = { "Content-Type": "application/json" };
  if (session) headers.Authorization = `Bearer ${session.token}`;
  let res;
  try {
    res = await fetch(path, body ? { method: "POST", headers, body: JSON.stringify(body) } : { headers });
  } catch {
    throw new Error("No connection. Check your network and try again.");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && session && !path.startsWith("/api/auth")) {
      store(null);
      throw new Error("Please log in again.");
    }
    throw new Error(typeof data.detail === "string" ? data.detail : "Please check what you typed.");
  }
  return data;
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function chip(ball, tag = "li") {
  let label = String(ball.runs_batter), kind = "";
  if (ball.is_wicket) { label = "W"; kind = "out"; }
  else if (ball.extra_type) label = ball.extra_type === "wide" ? "Wd" : "Nb";
  else if (ball.runs_batter === 4) kind = "four";
  else if (ball.runs_batter === 6) kind = "six";
  return element(tag, label, `chip ${kind}`);
}

function feedRow(ball) {
  const row = document.createElement("li");
  row.dataset.seq = ball.seq;
  row.append(element("span", `${ball.over - 1}.${ball.ball}`, "muted"), chip(ball, "span"),
    element("span", ball.commentary || `${ball.bowler} to ${ball.batter}`));
  return row;
}

function showScore(score, innings) {
  if (!score) return;
  $("batting").textContent = `${teams[innings - 1]} batting`;
  $("total").textContent = `${score.runs}/${score.wickets}`;
  $("overs").textContent = `(${score.overs} overs)`;
  const need = score.target ? ` · Target ${score.target}, need ${Math.max(score.target - score.runs, 0)}` : "";
  $("rate").textContent = `Run rate ${score.run_rate}${need}`;
}

function showOver() {
  const last = balls.at(-1);
  if (!last) return;
  const over = balls.filter((b) => b.innings === last.innings && b.over === last.over);
  $("thisOver").replaceChildren(...over.map((b) => chip(b)));
  $("players").textContent = `${last.batter} facing ${last.bowler}`;
}

function addBall(ball, live) {
  if (ball.seq <= lastSeq) return;           // already have it
  lastSeq = ball.seq;
  if (balls.length && balls[0].game !== ball.game) {   // a new match began
    balls = [];
    $("feed").replaceChildren();
    for (const key of Object.keys(picks)) delete picks[key];
  }
  balls.push(ball);
  $("feed").prepend(feedRow(ball));
  while ($("feed").children.length > 60) $("feed").lastChild.remove();
  $("feedState").textContent = "";
  showOver();
  if (ball.score) showScore(ball.score, ball.innings);
  if (ball.score) save(ball);
  if (live && ball.is_wicket) $("announce").textContent = `Wicket! ${ball.batter} is out.`;
  const key = `${ball.game}-${ball.innings}-${ball.over}`;
  if (key !== overKey) {
    overKey = key;
    refreshPredict();
  }
}

// The last scorecard is kept on the phone, so it can be read with no network.
function save(ball) {
  try {
    localStorage.setItem("card", JSON.stringify({ teams, balls: balls.slice(-30), score: ball.score }));
  } catch {}
}

function clearFeed() {
  balls = [];
  lastSeq = 0;
  overKey = "";
  $("feed").replaceChildren();
}

function showSaved() {
  let card;
  try { card = JSON.parse(localStorage.getItem("card")); } catch {}
  if (!card?.balls.length) return false;
  clearFeed();
  teams = card.teams;
  balls = card.balls;
  balls.forEach((b) => $("feed").prepend(feedRow(b)));
  showScore(card.score, balls.at(-1).innings);
  showOver();
  $("status").textContent = "Offline";
  $("feedState").textContent = "You're offline. This is the last scorecard you saw.";
  return true;
}

let starting = false;

async function start() {
  if (starting) return;
  starting = true;
  $("retry").hidden = true;
  $("feedState").textContent = "Loading balls…";
  try {
    const match = (await api("/api/matches")).matches.find((m) => m.id === MATCH);
    teams = [match.team_a, match.team_b];
    clearFeed();
    if (match.score) {
      showScore(match.score, match.score.innings);
      const since = Math.max(match.score.last_seq - 30, 0);
      for (const b of (await api(`${API}/balls?since=${since}`)).balls) {
        if (b.game >= match.score.game) addBall(b, false);
      }
    } else {
      $("batting").textContent = `${teams[0]} v ${teams[1]}`;
      $("feedState").textContent = "No balls yet. The first one is on its way.";
    }
    connect();
    loadChat();
    loadSummaries();
    refreshPredict();
  } catch (error) {
    if (!showSaved()) $("feedState").textContent = error.message;
    $("retry").hidden = false;
    starting = false;
  }
}

function connect() {
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  const since = lastSeq ? `&since=${lastSeq}` : "";   // asks for missed balls
  const socket = new WebSocket(`${scheme}://${location.host}/ws?matchId=${MATCH}${since}`);
  const reconnect = () => {
    socket.onclose = socket.onmessage = null;
    clearTimeout(watchdog);
    socket.close();
    $("status").textContent = "Reconnecting…";
    setTimeout(connect, delay);
    delay = Math.min(delay * 2, 10000);
  };
  // Balls arrive every few seconds, so silence means the connection is dead.
  const stayAlive = () => {
    clearTimeout(watchdog);
    watchdog = setTimeout(reconnect, 12000);
  };
  stayAlive();
  socket.onopen = () => { delay = 1000; $("status").textContent = "● Live"; };
  socket.onmessage = (event) => {
    stayAlive();
    const m = JSON.parse(event.data);
    if (m.type === "ball") addBall(m, true);
    else if (m.type === "chat") addMessage(m);
    else if (m.type === "summary") loadSummaries();
    else if (m.type === "commentary") {
      const row = $("feed").querySelector(`[data-seq="${m.ball_seq}"]`);
      if (row) row.lastChild.textContent = m.commentary;
    }
  };
  socket.onclose = reconnect;
}

// Innings summaries
async function loadSummaries() {
  try {
    const rows = (await api(`${API}/summary`)).summaries;
    $("summaries").replaceChildren(...rows.map((s, i) => {
      const card = element("details", "", "summary");
      card.open = i === 0;                      // newest one is expanded
      const list = document.createElement("ul");
      list.append(...s.highlights.map((h) => element("li", h)));
      const earlier = s.game < balls.at(-1)?.game ? " (previous match)" : "";
      card.append(element("summary", `${s.team} innings summary${earlier}`), element("p", s.headline));
      if (s.story) card.append(element("p", s.story, "muted"));
      card.append(list);
      return card;
    }));
  } catch {}                                    // the live feed matters more
}

// Predictions
const pickKey = () => `${open.innings}-${open.over}`;

function showPicks() {
  for (const button of document.querySelectorAll("[data-bucket]")) {
    button.setAttribute("aria-pressed", String(open && picks[pickKey()] === button.dataset.bucket));
    button.disabled = Boolean(open && picks[pickKey()]);
  }
}

async function refreshPredict() {
  try {
    open = await api(`${API}/predictions/open`);
    $("openOver").textContent = `Innings ${open.innings}, over ${open.over}`;
    $("predictMsg").textContent = picks[pickKey()] ? `Your guess: ${picks[pickKey()]} runs` : "";
    showPicks();
    const rows = (await api(`${API}/leaderboard`)).leaderboard;
    $("boardState").textContent = rows.length ? "" : "No predictions yet. Be the first.";
    $("board").replaceChildren(...rows.map((r) => {
      const row = element("li", "");
      row.append(element("span", `${r.rank}. ${r.name}`), element("strong", `${r.points} pts`));
      return row;
    }));
  } catch (error) {
    $("boardState").textContent = error.message;
  }
}

async function predict(bucket) {
  if (!session) return $("login").showModal();
  if (!open) return;
  try {
    await api(`${API}/predictions`, { ...open, bucket });
    picks[pickKey()] = bucket;
    $("predictMsg").textContent = `Locked in: ${bucket} runs`;
    showPicks();
  } catch (error) {
    $("predictMsg").textContent = error.message;
  }
}

// Chat
function addMessage(m) {
  if ($("messages").querySelector(`[data-id="${m.id}"]`)) return;
  const row = element("li", "");
  row.dataset.id = m.id;
  row.append(element("b", m.name), element("span", m.text));
  $("messages").append(row);
  while ($("messages").children.length > 100) $("messages").firstChild.remove();
  $("messages").scrollTop = $("messages").scrollHeight;
  $("chatState").textContent = "";
}

async function loadChat() {
  try {
    const rows = (await api(`${API}/chat`)).messages;
    $("chatState").textContent = rows.length ? "" : "No messages yet. Start the chat.";
    rows.forEach(addMessage);
  } catch (error) {
    $("chatState").textContent = error.message;
  }
}

$("chatForm").onsubmit = async (event) => {
  event.preventDefault();
  if (!session) return $("login").showModal();
  const text = $("chatText").value.trim();
  if (!text) return;
  $("chatMsg").textContent = "Sending…";
  try {
    addMessage(await api(`${API}/chat`, { text }));
    $("chatText").value = "";
    $("chatMsg").textContent = "";
  } catch (error) {
    $("chatMsg").textContent = error.message;
  }
};

// Ask the match
$("askForm").onsubmit = (event) => {
  event.preventDefault();
  askMatch();
};

async function askMatch() {
  if (!session) return $("login").showModal();
  $("answer").textContent = "Checking the scorebook…";
  try {
    $("answer").textContent = (await api(`${API}/ask`, { question: $("askText").value })).answer;
  } catch (error) {
    $("answer").textContent = error.message;
  }
}
for (const button of document.querySelectorAll(".suggest button")) {
  button.onclick = () => { $("askText").value = button.textContent; $("askForm").requestSubmit(); };
}

// Voice questions, where the browser supports speech recognition
const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
if (Speech) {
  $("mic").hidden = false;
  $("mic").onclick = () => {
    if (!session) return $("login").showModal();
    const listener = new Speech();
    listener.lang = "en-IN";
    listener.onresult = async (event) => {
      $("askText").value = event.results[0][0].transcript;
      await askMatch();
      window.speechSynthesis?.speak(new SpeechSynthesisUtterance($("answer").textContent));
    };
    listener.onerror = (event) => {
      const reasons = {
        "not-allowed": "The microphone is blocked. Allow it for this site in your browser settings.",
        "service-not-allowed": "Voice input is turned off on this device. Please type your question.",
        "audio-capture": "No microphone was found.",
        "no-speech": "I didn't hear anything. Tap the mic and speak straight away.",
        network: "Voice input needs a network connection.",
      };
      $("answer").textContent = reasons[event.error] || `Voice input failed (${event.error}). Please type it.`;
    };
    listener.start();
    $("answer").textContent = "Listening…";
  };
}

// Login
$("account").onclick = () => (session ? store(null) : $("login").showModal());
$("close").onclick = () => $("login").close();
$("switch").onclick = () => {
  signingUp = !signingUp;
  $("nameRow").hidden = !signingUp;
  $("name").required = signingUp;
  $("loginTitle").textContent = $("submit").textContent = signingUp ? "Sign up" : "Log in";
  $("switch").textContent = signingUp ? "Have an account? Log in" : "New here? Create an account";
  $("loginMsg").textContent = "";
};
$("loginForm").onsubmit = async (event) => {
  event.preventDefault();
  const body = { email: $("email").value, password: $("password").value };
  if (signingUp) body.name = $("name").value;
  $("submit").disabled = true;
  try {
    store(await api(`/api/auth/${signingUp ? "signup" : "login"}`, body));
    $("loginForm").reset();
    $("loginMsg").textContent = "";
    $("login").close();
  } catch (error) {
    $("loginMsg").textContent = error.message;
  }
  $("submit").disabled = false;
};

// Tabs, with arrow-key support
const tabs = [...document.querySelectorAll('[role="tab"]')];
function select(tab) {
  for (const t of tabs) {
    const on = t === tab;
    t.setAttribute("aria-selected", String(on));
    t.tabIndex = on ? 0 : -1;
    $(t.getAttribute("aria-controls")).hidden = !on;
  }
  if (tab.id === "tab-chat") $("messages").scrollTop = $("messages").scrollHeight;
}
tabs.forEach((tab, i) => {
  tab.onclick = () => select(tab);
  tab.onkeydown = (event) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!step) return;
    const next = tabs[(i + step + tabs.length) % tabs.length];
    next.focus();
    select(next);
  };
});
for (const button of document.querySelectorAll("[data-bucket]")) {
  button.onclick = () => predict(button.dataset.bucket);
}
$("retry").onclick = start;

window.addEventListener("online", () => { if (!$("retry").hidden) start(); });
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js");

store(session);
start();
