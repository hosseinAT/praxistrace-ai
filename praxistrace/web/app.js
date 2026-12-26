"use strict";
const $ = (id) => document.getElementById(id);
const titles = {
  tickets: "Vorgänge",
  search: "Wissenssuche",
  lab: "FHIR-Prüfung",
  metrics: "Auswertung",
};
const state = {
  open: "Offen",
  review: "In Prüfung",
  returned: "Zurückgegeben",
  approved: "Freigegeben",
  closed: "Abgeschlossen",
};
const roles = {
  support: "Support",
  qa: "QA",
  ops: "Betrieb",
  product: "Produkt",
};
const action = {
  create: "Vorgang angelegt",
  propose: "Vorschlag eingereicht",
  approve: "Vorschlag freigegeben",
  return: "Zurückgegeben",
  close: "Vorgang abgeschlossen",
};
const reasons = {
  missing_evidence: "Beleg fehlt",
  wrong_path: "Prüfweg unpassend",
  repeat_test: "Erneuter Test nötig",
};
let selected = 1,
  view = "tickets",
  revision = 0,
  lastAnswer = null;
const el = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text != null) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
const block = (cls, ...nodes) => {
  const d = el("div", null, cls);
  d.append(...nodes);
  return d;
};
const tag = (text, cls = "") => el("span", text, "tag " + cls);
const button = (text, cls, fn) => {
  const b = el("button", text, cls);
  b.type = "button";
  b.onclick = () => busy(b, fn);
  return b;
};
function notice(text = "") {
  $("notice").hidden = !text;
  $("notice").textContent = text;
}
async function busy(target, fn) {
  if (target.disabled) return;
  notice();
  target.disabled = true;
  try {
    await fn();
  } catch (err) {
    notice(err.message);
  } finally {
    target.disabled = false;
  }
}
async function api(path, body) {
  const headers = { "X-Demo-Role": $("role").value };
  const options = { headers };
  if (body) {
    options.method = "POST";
    options.body = JSON.stringify(body);
    headers["Content-Type"] = "application/json";
  }
  const response = await fetch("/v1/" + path, options);
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw Error(err.detail || "Dienst nicht verfügbar.");
  }
  return response.json();
}
function showSources(citations) {
  const node = block("actions");
  const seen = new Set();
  for (const c of citations) {
    if (seen.has(c.id)) continue;
    seen.add(c.id);
    node.append(
      button(c.title + " · S. " + c.page + " ↗", "link", async () => {
        const p = await api("sources/" + encodeURIComponent(c.id));
        $("excerpt").replaceChildren(
          el("h3", p.title + " · Seite " + p.page),
          el("h2", p.section),
          el("p", p.text),
          el("span", p.id, "code"),
        );
        $("source").showModal();
      }),
    );
  }
  return node;
}
function question(text) {
  $("question").value = text;
  $("area").value = "";
  location.hash = "search";
  $("ask").requestSubmit();
}
async function showTickets() {
  const token = ++revision;
  const rows = await api(
    "tickets" + ($("state").value ? "?state=" + $("state").value : ""),
  );
  if (token !== revision) return;
  $("total").textContent = "Eingang · " + rows.length;
  const pane = $("detail");
  const current = rows.find((t) => t.id === selected) || rows[0];
  $("inbox").replaceChildren();
  if (!current) {
    pane.replaceChildren(el("p", "Keine Vorgänge für diesen Filter."));
    return;
  }
  selected = current.id;
  for (const t of rows.sort((a, b) => a.id - b.id)) {
    const b = button(
      "",
      "item" + (t.id === selected ? " active" : ""),
      async () => {
        selected = t.id;
        await showTickets();
      },
    );
    b.append(
      block("line", el("span", t.code, "code"), tag(state[t.status], t.status)),
      el("strong", t.title),
      el("span", "#" + t.id + " · " + t.team + " · " + t.priority, "small"),
    );
    $("inbox").append(b);
  }
  $("inbox").querySelector(".active")?.scrollIntoView({ block: "nearest" });
  const history = await api("tickets/" + selected + "/events");
  if (token !== revision) return;
  const t = current;
  pane.replaceChildren(
    block(
      "meta",
      el("strong", t.code, "code"),
      tag(t.priority, t.priority),
      tag(state[t.status], t.status),
    ),
    el("h2", t.title),
    block(
      "strip",
      el("span", "Vorgang #" + t.id),
      el("span", t.team),
      el("span", "Version " + t.version),
    ),
  );
  const steps = el("ol", null, "steps");
  const pos = { open: 0, returned: 0, review: 1, approved: 2, closed: 3 }[
    t.status
  ];
  ["Eingang", "QA-Prüfung", "Freigabe", "Abschluss"].forEach((label, i) =>
    steps.append(el("li", label, i === pos ? "active" : i < pos ? "done" : "")),
  );
  pane.append(steps);
  const card = block("card primarycard");
  if (t.citations.length) {
    const list = el("ol");
    for (const c of t.citations) list.append(el("li", c.quote));
    card.append(
      el(
        "h3",
        t.status === "returned"
          ? "Vorschlag zur Überarbeitung"
          : "Belegter Vorschlag",
      ),
      list,
      showSources(t.citations),
    );
  } else {
    card.append(
      el("h3", "Passende Anleitung finden"),
      el(
        "p",
        "Der Assistent durchsucht Handbücher und Protokolle nach " +
          t.code +
          ". Prüfe die Fundstellen vor der Freigabe.",
      ),
      button("Wissenssuche öffnen ↗", "link", () =>
        question("Was tun bei " + t.code + "?"),
      ),
    );
  }
  pane.append(card);
  const actions = block("actions");
  const role = $("role").value;
  const submit = async (kind, reason) => {
    await api("tickets/" + t.id + "/transition", {
      version: t.version,
      action: kind,
      reason,
    });
    $("state").value = "";
    await showTickets();
  };
  const next = ["support", "qa", "ops", null][pos];
  if (!next) {
    actions.append(tag("Abgeschlossen · Kein externer Versand", "ok"));
  } else if (role !== next) {
    actions.append(
      button(
        "Zur Demorolle " + roles[next] + " wechseln",
        "secondary",
        async () => {
          $("role").value = next;
          await showTickets();
        },
      ),
    );
  } else if (pos === 0) {
    actions.append(
      button("Vorschlag zur Prüfung erstellen", "primary", () =>
        submit("propose"),
      ),
    );
  } else if (pos === 1) {
    const select = el("select");
    select.setAttribute("aria-label", "Rückgabegrund");
    Object.entries(reasons).forEach(([key, label]) =>
      select.add(new Option(label, key)),
    );
    actions.append(
      button("Freigeben", "primary", () => submit("approve")),
      select,
      button("Zurückgeben", "secondary", () => submit("return", select.value)),
    );
  } else {
    actions.append(
      button("Vorgang abschließen", "primary", () => submit("close")),
    );
  }
  pane.append(actions);
  const line = block("timeline", el("h3", "Verlauf"));
  for (const e of history.slice().reverse()) {
    line.append(
      block(
        "event",
        el("i"),
        el("strong", roles[e.actor_role]),
        el(
          "span",
          action[e.action] + (e.reason ? " · " + reasons[e.reason] : ""),
        ),
        el(
          "time",
          new Date(e.created * 1000).toLocaleString("de-DE", {
            dateStyle: "short",
            timeStyle: "short",
          }),
        ),
      ),
    );
  }
  pane.append(line);
}
async function ask() {
  const out = $("answer");
  out.replaceChildren(el("p", "Quellen werden geprüft …"));
  try {
    const a = await api("ask", {
      text: $("question").value,
      area: $("area").value || null,
    });
    lastAnswer = a.request_id;
    const result = block(
      "card primarycard",
      el(
        "h3",
        a.status === "answered"
          ? "Antwort mit Belegen"
          : "Keine belastbare Antwort",
      ),
      el("p", a.answer),
      showSources(a.citations),
    );
    out.replaceChildren(
      result,
      el("span", a.mode + " · " + a.latency_ms + " ms", "small"),
    );
    const row = block("actions");
    for (const [key, label] of [
      ["helpful", "Hilfreich"],
      ["wrong_source", "Falsche Quelle"],
      ["incomplete", "Unvollständig"],
    ]) {
      row.append(
        button(label, "secondary", async () => {
          await api("feedback/" + a.request_id, { rating: key });
          if (lastAnswer === a.request_id)
            row.replaceChildren(tag("Bewertung gespeichert", "ok"));
        }),
      );
    }
    out.append(row);
  } catch (e) {
    out.replaceChildren();
    throw e;
  }
}
function sample() {
  const kind = $("sample").value;
  const att = {
    contentType: kind === "wrong" ? "text/plain" : "application/pdf",
    data: btoa("%PDF-1.7\n% demo"),
  };
  if (kind === "url") att.url = "https://invalid.example/test.pdf";
  if (kind === "size") att.size = 9000000;
  if (kind === "missing") delete att.data;
  return {
    resourceType: "DocumentReference",
    status: kind === "status" ? "superseded" : "current",
    content: [{ attachment: att }],
  };
}
function loadSample() {
  $("payload").textContent = JSON.stringify(sample(), null, 2);
  $("outcome").replaceChildren(
    el("p", "Starte die Vorprüfung, um das Ergebnis zu sehen."),
  );
}
async function preflight() {
  const result = await api("inspect", sample());
  const out = $("outcome");
  out.replaceChildren();
  for (const finding of result.issue) {
    const ok = finding.severity === "information";
    const code = finding.details.text.split(" ")[0];
    const card = block(
      "card",
      tag(finding.severity, ok ? "ok" : "returned"),
      el("p", finding.details.text),
      el("code", finding.expression[0]),
    );
    if (!ok) {
      const event_id =
        "EVT-" +
        crypto.randomUUID().replaceAll("-", "").slice(0, 16).toUpperCase();
      card.append(
        block(
          "actions",
          button("Vorgang anlegen", "primary", async () => {
            const ticket = await api("tickets", { event_id, code });
            selected = ticket.id;
            $("state").value = "";
            location.hash = "tickets";
          }),
          button("Quelle suchen", "secondary", () =>
            question("Was tun bei " + code + "?"),
          ),
        ),
      );
      if ($("role").value !== "support")
        card.append(
          el("p", "Für neue Vorgänge zur Demorolle Support wechseln."),
        );
    }
    out.append(card);
  }
  out.append(el("pre", JSON.stringify(result, null, 2)));
}
function distribution(title, values) {
  const card = block("panel detail", el("h2", title));
  if (!Object.keys(values).length) card.append(el("p", "Noch keine Einträge."));
  for (const [k, v] of Object.entries(values)) {
    const p = el("progress");
    p.max = Math.max(...Object.values(values), 1);
    p.value = v;
    p.setAttribute("aria-label", k);
    card.append(
      block(
        "meter",
        block("line", el("span", state[k] || k), el("strong", String(v))),
        p,
      ),
    );
  }
  return card;
}
async function metrics() {
  const m = await api("summary");
  const stats = block("stats");
  const count = (o) => Object.values(o).reduce((a, b) => a + b, 0);
  for (const [label, v] of [
    ["Aktive Vorgänge", count(m.teams)],
    ["QA-Rückgaben", m.returns],
    ["Anfragen", count(m.requests)],
    ["Ø Antwortzeit", m.mean_ms == null ? "–" : m.mean_ms + " ms"],
  ]) {
    stats.append(
      block("panel stat", el("span", label, "small"), el("strong", String(v))),
    );
  }
  const dist = block(
    "layout equal",
    distribution("Status", m.states),
    distribution("Aktive Vorgänge je Team", m.teams),
    distribution("Häufigste offene Fehler", m.codes),
    distribution("Bewertungen", {
      Hilfreich: m.feedback.helpful || 0,
      "Falsche Quelle": m.feedback.wrong_source || 0,
      Unvollständig: m.feedback.incomplete || 0,
    }),
  );
  $("report").replaceChildren(stats, dist);
}
async function navigate() {
  const key = location.hash.slice(1);
  view = Object.hasOwn(titles, key) ? key : "tickets";
  notice();
  for (const k of Object.keys(titles)) $(k).hidden = k !== view;
  $("page-title").textContent = titles[view];
  document
    .querySelectorAll("nav a")
    .forEach((a) => a.classList.toggle("active", a.hash === "#" + view));
  try {
    if (view === "tickets") await showTickets();
    if (view === "metrics") await metrics();
  } catch (e) {
    notice(e.message);
  }
}
$("role").onchange = () => {
  $("answer").replaceChildren();
  loadSample();
  navigate();
};
$("state").onchange = navigate;
$("ask").onsubmit = (e) => {
  e.preventDefault();
  busy($("ask").querySelector("button"), ask);
};
$("inspect").onclick = () => busy($("inspect"), preflight);
$("sample").onchange = loadSample;
window.addEventListener("hashchange", navigate);
for (const q of [
  "Was tun bei OPS-503?",
  "Wie lange ist die Aufbewahrungsdauer für Anfragestatistiken?",
  "Wer darf das Ticket nach Freigabe abschließen?",
  "Was bedeutet IMP-999?",
]) {
  $("examples").append(button(q, "example", () => question(q)));
}
loadSample();
navigate();
api("info")
  .then((i) => {
    $("engine").textContent =
      {
        extractive: "Extraktive Antworten",
        local: "Lokales Sprachmodell",
        azure: "Azure OpenAI",
      }[i.generator] +
      " · " +
      i.backend.toUpperCase() +
      " · " +
      i.passages +
      " Abschnitte";
    $("inventory").textContent =
      i.documents +
      " Dokumente mit " +
      i.passages +
      " Abschnitten. Das Ranking kombiniert Stichwörter und Vektoren.";
  })
  .catch((e) => notice(e.message));
