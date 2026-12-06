// Advisor view: a form and a chat over the same pipeline.
// Rule-based suggestions (advisor.js) always work; when the server has a
// DeepSeek key, the AI can review them (form) or hold the conversation (chat).

import { codesIn, matchScheme, matchVariant, parseTerm, recommend } from "./advisor.js";
import { tr } from "./i18n.js";
import { activeSummers, exemptCodes, summerOrder } from "./rules.js";

const TERM_COUNT = 12;
const TOKEN = /^([A-Z]{2,5}\d{4}[A-Z]{0,2}|PED1[12]XX|GE[A-D])$/;
const parseCodes = (text) => [...new Set((text || "").toUpperCase().replace(/([A-Z]{2,5})\s+(\d{4})/g, "$1$2").split(/[\s,;/、，]+/).filter((t) => TOKEN.test(t)))];

export function initAdvisor(X) {
  const { h, $, $$, api, store, CAT, C, ME, SCHEMES, loadScheme, termName } = X;
  const state = Object.assign({ major: "", variant: "", term: null, done: null, units: 18, interests: "", avoid: "", intl: false, mode: "form" }, store.get("cx-advisor", {}));
  const save = () => store.set("cx-advisor", { ...state, chat: undefined });
  let last = null; // { result, scheme, variant, picks }

  // ---------------------------------------------------------- defaults from the planner
  function planDone(term) {
    const p = X.getPlan();
    const summers = activeSummers(p).filter((_, y) => summerOrder(y) < term).flat();
    return [...(p.done || []), ...exemptCodes(p), ...p.terms.slice(0, term).flat(), ...summers].filter((c) => !c.startsWith("@"));
  }
  function fromPlanner() {
    const p = X.getPlan();
    if (!state.major) {
      if (p.major === "ai") { state.major = "ai"; state.variant = p.stream || "none"; }
      else if (SCHEMES.some((s) => s.id === p.major)) { state.major = p.major; state.variant = p.variant || ""; }
    }
    if (state.term == null) state.term = p.now || 0;
    if (state.done == null) state.done = planDone(state.term).join(", ");
  }
  fromPlanner();

  // ---------------------------------------------------------- form
  X.fillMajors($("#adv-major"), { planner: false });
  const termSel = $("#adv-term");
  termSel.append(...Array.from({ length: TERM_COUNT }, (_, i) => h("option", { value: i }, termName(i))));

  async function syncVariant() {
    const wrap = $("#adv-variant-wrap"), sel = $("#adv-variant");
    if (!state.major) { wrap.hidden = true; return; }
    const s = await loadScheme(state.major);
    wrap.hidden = s.variants.length < 2;
    $("#adv-variant-label").textContent = s.variant_label || tr("Stream");
    if (!s.variants.some((v) => v.id === state.variant)) state.variant = s.variants[0].id;
    sel.innerHTML = "";
    sel.append(...s.variants.map((v) => h("option", { value: v.id, selected: v.id === state.variant }, v.label)));
    renderSummary();
  }
  // One line instead of five fields: "Using Artificial Intelligence · No Stream · Y1 T1 · 6 courses done".
  function renderSummary() {
    const opt = (sel) => sel.selectedOptions[0]?.textContent || "";
    const done = (state.done || "").split(/[\s,;]+/).filter(Boolean).length;
    const parts = state.major ? [opt($("#adv-major")), $("#adv-variant-wrap").hidden ? "" : opt($("#adv-variant")), termName(state.term ?? 0),
      done === 1 ? tr("1 course done") : tr("{n} courses done", { n: done })] : [tr("no programme chosen yet")];
    $("#adv-summary").textContent = parts.filter(Boolean).join(" · ");
    if (!state.major) $("#adv-setup").open = true;
  }
  function renderForm() {
    $("#adv-major").value = state.major;
    termSel.value = String(state.term ?? 0);
    $("#adv-done").value = state.done || "";
    $("#adv-units").value = state.units;
    $("#adv-interests").value = state.interests;
    $("#adv-avoid").value = state.avoid;
    $("#adv-intl").checked = state.intl;
    renderSummary();
    syncVariant();
  }
  renderForm();
  // A major chosen in My plan after the page loaded: take it (and the plan's term and finished courses) when the Advisor opens.
  addEventListener("hashchange", () => {
    if (!location.hash.startsWith("#/advisor") || state.major) return;
    state.term = null; state.done = null;
    fromPlanner();
    if (state.major) { save(); renderForm(); }
  });
  $("#adv-major").addEventListener("change", async (e) => { state.major = e.target.value; state.variant = ""; await syncVariant(); save(); });
  $("#adv-variant").addEventListener("change", (e) => { state.variant = e.target.value; save(); });
  termSel.addEventListener("change", (e) => { state.term = Number(e.target.value); save(); });
  $("#adv-done").addEventListener("change", (e) => { state.done = e.target.value; save(); });
  $("#adv-units").addEventListener("change", (e) => { state.units = Math.max(6, Math.min(21, Number(e.target.value) || 18)); save(); });
  $("#adv-interests").addEventListener("change", (e) => { state.interests = e.target.value; save(); });
  $("#adv-avoid").addEventListener("change", (e) => { state.avoid = e.target.value; save(); });
  $("#adv-intl").addEventListener("change", (e) => { state.intl = e.target.checked; save(); });
  $("#adv-from-plan").addEventListener("click", (e) => { e.preventDefault(); state.done = planDone(state.term ?? 0).join(", "); $("#adv-done").value = state.done; save(); renderSummary(); });
  $("#adv-setup").addEventListener("change", () => setTimeout(renderSummary));
  $("#adv-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    for (const id of ["#adv-done", "#adv-interests", "#adv-avoid", "#adv-units"]) $(id).dispatchEvent(new Event("change"));
    if (!state.major) { $("#adv-setup").open = true; $("#adv-major").focus(); return; }
    setMode("form");
    await runAndShow();
  });

  for (const b of $$(".adv-mode")) b.addEventListener("click", () => setMode(b.dataset.mode));
  function setMode(mode) {
    state.mode = mode;
    for (const b of $$(".adv-mode")) b.setAttribute("aria-selected", String(b.dataset.mode === mode));
    $("#adv-result").hidden = mode !== "form";
    $("#adv-chat").hidden = mode !== "chat";
    if (mode === "chat") startChat();
    save();
  }

  // ---------------------------------------------------------- the pipeline
  async function interestScores(text) {
    if (!text.trim()) return {};
    const { hits } = await api(`/api/search?q=${encodeURIComponent(text.slice(0, 200))}&limit=150`);
    const top = hits[0]?.score || 1;
    return Object.fromEntries(hits.map((x) => [x.code, x.score / top]));
  }
  const offered = (code) => (C[code]?.offerings?.usual_terms?.length ? C[code].offerings.usual_terms : null);

  async function run() {
    const scheme = await loadScheme(state.major);
    const variant = scheme.variants.some((v) => v.id === state.variant) ? state.variant : scheme.variants[0].id;
    const have = new Set(parseCodes(state.done));
    const result = recommend({ scheme, variant, have, term: state.term ?? 0, catalog: CAT, maxUnits: state.units, interest: await interestScores(state.interests),
      avoid: new Set(parseCodes(state.avoid)), offered, international: state.intl });
    last = { result, scheme, variant, have, picks: [...result.picks], ai: null };
    return last;
  }

  function context() {
    const { result, scheme, variant, have, picks } = last;
    const v = scheme.variants.find((x) => x.id === variant);
    return { programme: scheme.programme, variant: scheme.variants.length > 1 ? v.label : "", term: result.termLabel, max_units: state.units,
      taken: [...have], open: result.open, interests: state.interests, avoid: state.avoid, draft: picks.map((p) => p.code) };
  }
  const cards = () => last.result.candidates.map((c) => ({ code: c.code, title: c.title, units: c.units, block: c.block, desc: c.desc, reasons: [...c.reasons, ...c.warnings] }));

  async function post(url, body) {
    const r = await fetch(url, { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    if (r.status === 401) { location.replace("/login.html"); throw new Error("login required"); }
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.detail || `error ${r.status}`);
    return data;
  }

  function addToPlanner(codes) {
    const p = X.getPlan();
    const t = last.result.term;
    if (!p.major || p.major === "other") {
      if (state.major === "ai") { p.major = "ai"; p.stream = last.variant; } else { p.major = state.major; p.variant = last.variant; }
    }
    X.ensureTerms(last.scheme);
    while (p.terms.length <= t) p.terms.push([]);
    const inPlan = new Set([...p.terms.flat(), ...activeSummers(p).flat(), ...exemptCodes(p)]);
    for (const c of codes) if (!inPlan.has(c)) p.terms[t].push(c);
    p.now = t;
    X.setPlan(p);
    X.renderPlanner();
    X.showView("planner");
  }

  // ---------------------------------------------------------- form results
  const total = (picks) => picks.reduce((s, p) => s + p.units, 0);

  async function runAndShow() {
    const box = $("#adv-result");
    box.innerHTML = "";
    box.append(h("p", { class: "muted" }, tr("Working…")));
    try { await run(); } catch (err) { box.innerHTML = ""; box.append(h("p", { class: "issue" }, tr("Could not build suggestions: {x}", { x: err.message }))); return; }
    showResult();
  }

  function pickCard(p, { ai } = {}) {
    const remove = () => { last.picks = last.picks.filter((x) => x.code !== p.code); showResult(); };
    const never = async () => { state.avoid = [state.avoid, p.code].filter(Boolean).join(", "); $("#adv-avoid").value = state.avoid; save(); await runAndShow(); };
    return h("div", { class: "pick sub", style: X.hueStyle(p.code) },
      h("header", {},
        h("a", { class: "pick-code", href: `#/course/${encodeURIComponent(p.code)}`, "data-peek": p.code }, p.code),
        h("span", { class: "pick-title" }, p.title), h("span", { class: "u" }, tr("{n} units", { n: p.units })),
        h("button", { class: "link small pick-never", type: "button", onclick: never }, tr("Never suggest")),
        h("button", { class: "icon-btn pick-x", type: "button", title: tr("Remove"), "aria-label": `${tr("Remove")} ${p.code}`, onclick: remove }, X.icon("x"))),
      ai ? h("div", { class: "ai" }, ai) : null,
      h("ul", {}, p.reasons.map((r) => h("li", {}, r))),
      p.warnings.length ? h("div", { class: "warnline" }, p.warnings.join(" · ")) : null);
  }

  function showResult() {
    const { result, scheme, variant, picks, ai } = last;
    const box = $("#adv-result");
    box.innerHTML = "";
    const v = scheme.variants.find((x) => x.id === variant);
    const sum = total(picks);
    const chosen = new Set(picks.map((p) => p.code));
    const aiReason = Object.fromEntries((ai?.picks || []).map((p) => [p.code, p.reason]));
    box.append(...[
      h("h2", {}, tr("Suggested for {term}", { term: result.termLabel })),
      h("div", { class: "muted small" }, `${scheme.programme}${scheme.variants.length > 1 ? ` · ${v.label}` : ""} · ${scheme.cohort}`),
      h("div", { class: "adv-sum" },
        h("span", { class: "big" }, tr("{a} / {b} units", { a: sum, b: state.units })), h("span", { class: "muted" }, tr("{n} courses", { n: picks.length })),
        h("span", { class: "muted" }, tr("major done so far: {a} / {b} units", { a: result.majorUnits, b: result.majorNeeded })),
        picks.length ? h("button", { type: "button", onclick: () => addToPlanner(picks.map((p) => p.code)) }, tr("Add to planner ({term})", { term: result.termLabel })) : null),
      sum > state.units ? h("p", { class: "issue" }, tr("Over your {n}-unit cap.", { n: state.units })) : null,
      !picks.length ? h("p", { class: "note" }, tr("No eligible course fills an open requirement. Check the courses you listed as done, or raise the unit cap.")) : null,
      ...picks.map((p) => pickCard(p, { ai: aiReason[p.code] })),
      aiBox(),
      result.alternatives.length ? h("h3", {}, tr("Also possible")) : null,
      h("div", { class: "alts" }, result.alternatives.filter((a) => !chosen.has(a.code)).map((a) =>
        h("button", { class: "ghost", type: "button", title: [...a.reasons, ...a.warnings].join("\n"), onclick: () => { last.picks = [...last.picks, a]; showResult(); } }, `+ ${a.code} ${a.title} (${a.units}u)`))),
      h("h3", {}, tr("Still open in your study scheme")),
      result.open.length ? h("ul", { class: "adv-open" }, result.open.map((x) => h("li", {}, x))) : h("p", { class: "muted" }, tr("Nothing: all requirements are covered by the courses you listed.")),
      h("p", { class: "note small" }, tr("Next term's class timetable is not loaded, so check in SIS that each course runs and has seats before registering. Prerequisites are the official SIS rules; the study scheme was converted from the registry PDF (see the planner's notes).")),
    ].filter(Boolean));
  }

  function aiBox() {
    if (!ME.advisor) return h("p", { class: "muted small" }, tr("These suggestions are rule-based. AI review is off on this server."));
    const { ai } = last;
    const box = h("div", { class: "ai-box" });
    if (!ai) {
      box.append(h("p", { class: "small" }, tr("Want a second opinion? The AI reads your interests and these candidates, and may reorder them. It can only pick courses that passed the checks above.")),
        h("button", { type: "button", onclick: async (e) => {
          e.target.disabled = true; e.target.textContent = tr("Asking…");
          try { last.ai = await post("/api/advisor/refine", { context: context(), candidates: cards() }); }
          catch (err) { last.ai = { error: err.message }; }
          showResult();
        } }, tr("Ask the AI advisor ({n} left today)", { n: ME.advisor_left ?? "?" })));
      return box;
    }
    if (ai.error) { box.append(h("p", { class: "issue" }, ai.error)); return box; }
    ME.advisor_left = ai.left;
    const byCode = Object.fromEntries(last.result.candidates.map((c) => [c.code, c]));
    box.append(h("h3", {}, tr("AI review")), ai.summary ? h("p", {}, ai.summary) : null,
      h("ol", {}, ai.picks.map((p) => h("li", {}, h("b", {}, p.code), ` ${byCode[p.code]?.title || ""}: ${p.reason}`))),
      ai.alternatives?.length ? h("p", { class: "small muted" }, tr("Alternatives:") + " " + ai.alternatives.map((a) => `${a.code} (${a.reason})`).join("; ")) : null,
      ai.questions?.length ? h("p", { class: "small" }, tr("To improve this:") + " " + ai.questions.join(" ")) : null,
      ai.dropped?.length ? h("p", { class: "small muted" }, tr("Removed from the AI's answer:") + " " + ai.dropped.join("; ")) : null,
      h("button", { type: "button", onclick: () => { last.picks = ai.picks.map((p) => byCode[p.code]).filter(Boolean); showResult(); } }, tr("Use the AI's picks")));
    return box;
  }

  // ---------------------------------------------------------- chat
  const log = $("#chat-log");
  let chat = [];          // {role, content} for the AI
  let pending = null;     // which question the guided chat is waiting for
  let started = false;
  const asked = new Set();

  // The AI writes a little Markdown: show **bold** as bold and drop heading marks, instead of printing the symbols.
  const rich = (text) => text.replace(/^#{1,4}\s+/gm, "").split(/\*\*(.+?)\*\*/g).map((part, i) => (i % 2 ? h("b", {}, part) : part));
  function say(role, text, ...extra) {
    log.append(h("li", { class: role === "user" ? "me" : "" }, ...(role !== "user" && typeof text === "string" ? rich(text) : [text]), ...extra));
    log.scrollTop = log.scrollHeight;
    if (typeof text === "string") chat.push({ role: role === "user" ? "user" : "assistant", content: text });
  }

  function startChat() {
    if (started) return;
    started = true;
    say("bot", ME.advisor
      ? tr("Hi! I'll help you choose next term's courses. Every course I suggest meets the official SIS prerequisites and is picked for your study scheme. A few quick questions first.")
      : tr("Hi! I'll help you choose next term's courses. Every suggestion meets the official SIS prerequisites and is picked for your study scheme. A few quick questions first (the AI chat is off on this server, so I follow a short script)."));
    ask();
  }

  async function ask() {
    if (!state.major) { pending = "major"; return say("bot", tr("Which programme are you in? (e.g. Computer Science and Engineering, Finance, Statistics…)")); }
    const scheme = await loadScheme(state.major);
    if (scheme.variants.length > 1 && !asked.has("variant")) {
      pending = "variant";
      return say("bot", tr("Which {x} of {p}?", { x: (scheme.variant_label || "stream").toLowerCase(), p: scheme.programme }) + " " + scheme.variants.map((v, i) => `${i + 1}. ${v.label}`).join("  ") + "  " + tr("(or say \"not sure\")"));
    }
    if (!asked.has("term")) { pending = "term"; return say("bot", tr("Which term are you planning for? (e.g. \"Y2 T1\" or \"year 2 term 1\")") + (state.term != null ? " " + tr("Press Enter for {term}.", { term: termName(state.term) }) : "")); }
    if (!asked.has("done")) {
      pending = "done";
      const fromPlan = planDone(state.term);
      return say("bot", tr("Which courses have you passed or are taking now? Paste the codes.") + " " + (fromPlan.length ? tr("Or say \"planner\" to use the {n} courses in your planner before {term}.", { n: fromPlan.length, term: termName(state.term) }) : tr("If you are just starting, say \"none\".")));
    }
    if (!asked.has("units")) { pending = "units"; return say("bot", tr("How many units do you want next term? (most students take 15-18; Enter for {n})", { n: state.units })); }
    if (!asked.has("interests")) { pending = "interests"; return say("bot", tr("What are you interested in, or aiming for after graduation? Any language is fine. (or \"skip\")")); }
    pending = null;
    await suggestInChat();
  }

  async function handle(text) {
    const t = text.trim();
    const lower = t.toLowerCase();
    if (/^(restart|start over|reset|重新开始|重来)$/i.test(t)) { Object.assign(state, { major: "", variant: "" }); asked.clear(); chat = []; save(); say("bot", tr("OK, from the start.")); return ask(); }
    if (pending === "major") {
      const s = matchScheme(t, SCHEMES);
      if (!s) return say("bot", tr("I couldn't match that to a study scheme. Try the full name, for example:") + " " + SCHEMES.slice(0, 6).map((x) => x.programme).join("; ") + " … " + tr("(or pick it in the form)"));
      state.major = s.id; state.variant = ""; await syncVariant(); renderForm(); save();
      say("bot", `${s.programme}, ${s.cohort}.`);
      return ask();
    }
    if (pending === "variant") {
      const scheme = await loadScheme(state.major);
      const v = /not sure|don'?t know|none|no stream|skip|不确定|不知道|跳过|无/.test(lower) ? (scheme.variants.find((x) => x.id === "none") || scheme.variants[0]) : matchVariant(t, scheme);
      if (!v) return say("bot", tr("Which one? Answer with the number or the name."));
      state.variant = v.id; asked.add("variant"); renderForm(); save();
      say("bot", `${v.label}.`);
      return ask();
    }
    if (pending === "term") {
      const term = t ? parseTerm(t) : state.term ?? -1;
      if (term < 0 || term >= TERM_COUNT) return say("bot", tr("Please write it like \"Y2 T1\" (year 2, term 1)."));
      state.term = term; asked.add("term"); renderForm(); save();
      return ask();
    }
    if (pending === "done") {
      if (/planner|规划|计划/.test(lower)) state.done = planDone(state.term).join(", ");
      else if (/^(none|nothing|no|new|-|i'?m new|无|没有|新生)$/.test(lower)) state.done = "";
      else {
        const codes = parseCodes(t);
        if (!codes.length) return say("bot", tr("I didn't see any course codes. Paste them like \"CSC1003, MAT1001\", or say \"none\" or \"planner\"."));
        state.done = codes.join(", ");
      }
      asked.add("done"); renderForm(); save();
      const n = parseCodes(state.done).length;
      if (n) say("bot", n === 1 ? tr("Got 1 course.") : tr("Got {n} courses.", { n }));
      return ask();
    }
    if (pending === "units") {
      const n = Number((t.match(/\d+/) || [])[0]);
      if (n) state.units = Math.max(6, Math.min(21, n));
      asked.add("units"); renderForm(); save();
      return ask();
    }
    if (pending === "interests") {
      if (!/^(skip|no|none|nothing|-|跳过|无|没有)$/.test(lower)) state.interests = t;
      asked.add("interests"); renderForm(); save();
      return ask();
    }
    // after a suggestion
    if (ME.advisor && last) return aiChat();
    const codes = codesIn(t);
    if (codes.length && /(no|not|without|remove|drop|avoid|don'?t)/.test(lower)) { state.avoid = [state.avoid, ...codes].filter(Boolean).join(", "); renderForm(); save(); return suggestInChat(tr("Leaving out {x}.", { x: codes.join(", ") })); }
    const units = /(\d{1,2})\s*(units?|credits?)/.exec(lower);
    if (units) { state.units = Math.max(6, Math.min(21, Number(units[1]))); renderForm(); save(); return suggestInChat(tr("Planning {n} units.", { n: state.units })); }
    if (/lighter|less|fewer|easier|轻松|少一点|少点/.test(lower)) { state.units = Math.max(9, state.units - 3); renderForm(); save(); return suggestInChat(tr("Lighter term: {n} units.", { n: state.units })); }
    if (t) { state.interests = t; renderForm(); save(); return suggestInChat(tr("Updated your interests.")); }
  }

  function planMessage(intro, picks) {
    const lines = picks.map((p) => `• ${p.code} ${p.title} (${p.units}u): ${(p.reason || p.reasons?.[0] || "")}${p.warnings?.length ? ` [${p.warnings[0]}]` : ""}`);
    const sum = picks.reduce((s, p) => s + (p.units || 0), 0);
    say("bot", `${intro}\n${lines.join("\n")}\n${tr("Total {n} units.", { n: sum })}`,
      h("div", { class: "actions" },
        h("button", { type: "button", onclick: () => addToPlanner(picks.map((p) => p.code)) }, tr("Add to planner ({term})", { term: last.result.termLabel })),
        h("button", { class: "ghost", type: "button", onclick: () => { last.picks = picks.map((p) => last.result.candidates.find((c) => c.code === p.code) || p); setMode("form"); showResult(); } }, tr("Show details"))));
  }

  async function suggestInChat(prefix = "") {
    try { await run(); } catch (err) { return say("bot", tr("Something went wrong: {x}", { x: err.message })); }
    const { result } = last;
    if (!result.picks.length) return say("bot", tr("I found no eligible course that fills an open requirement. Check the courses you listed, or raise the units."));
    if (ME.advisor) return aiChat(prefix);
    planMessage(`${prefix ? prefix + " " : ""}${tr("For {term} I suggest:", { term: result.termLabel })}`, result.picks);
    say("bot", tr("You can say things like \"no CSC3001\", \"15 units\", \"lighter\", or tell me more about your interests. \"restart\" starts over."));
  }

  async function aiChat(prefix = "") {
    if (!last) await run();
    const typing = h("li", { class: "muted" }, "…");
    log.append(typing);
    try {
      const msgs = chat.length ? chat : [{ role: "user", content: "Please suggest my courses for next term." }];
      const out = await post("/api/advisor/chat", { messages: msgs.slice(-20), context: context(), candidates: cards() });
      typing.remove();
      ME.advisor_left = out.left;
      if (out.reply) say("bot", (prefix ? prefix + "\n" : "") + out.reply);
      if (out.plan?.picks?.length) {
        const byCode = Object.fromEntries(last.result.candidates.map((c) => [c.code, c]));
        planMessage(tr("Plan:"), out.plan.picks.map((p) => ({ ...byCode[p.code], reason: p.reason })));
      }
    } catch (err) {
      typing.remove();
      say("bot", tr("The AI did not answer ({x}). Here is the rule-based suggestion instead.", { x: err.message }));
      planMessage(tr("For {term}:", { term: last.result.termLabel }), last.result.picks);
    }
  }

  $("#chat-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = $("#chat-text");
    const text = input.value;
    input.value = "";
    if (!text.trim() && !["term", "units"].includes(pending)) return;
    if (text.trim()) say("user", text);
    await handle(text);
  });

  setMode(state.mode === "chat" ? "chat" : "form");
}
