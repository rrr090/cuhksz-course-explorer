import { LANG, setLang, tr, translateTree } from "./i18n.js";

const $ = (s) => document.querySelector(s);
document.documentElement.lang = LANG === "zh" ? "zh-CN" : "en";
translateTree(document.body);
$("#lang-toggle").textContent = LANG === "zh" ? "English" : "中文";
$("#lang-toggle").addEventListener("click", () => setLang(LANG === "zh" ? "en" : "zh"));
const msg = (text, bad = true) => { $("#msg").textContent = text; $("#msg").classList.toggle("bad", bad); };

async function post(url, body) {
  const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || `Error ${r.status}`);
  return data;
}

// Already signed in? Go straight to the app.
fetch("/api/me").then((r) => { if (r.ok) location.replace("/"); });

$("#step-email").addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = e.submitter;
  btn.disabled = true;
  msg(tr("Sending…"), false);
  try {
    const { email, demo } = await post("/api/auth/start", { email: $("#email").value });
    $("#sent-to").textContent = email;
    $("#code-sent").hidden = !!demo;
    $("#code-demo").hidden = !demo;
    $("#step-email").hidden = true;
    $("#step-code").hidden = false;
    $("#code").focus();
    msg(demo ? "" : tr("Check your inbox (and the junk folder)."), false);
  } catch (err) {
    msg(err.message);
  } finally {
    btn.disabled = false;
  }
});

$("#step-code").addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = e.submitter;
  btn.disabled = true;
  try {
    await post("/api/auth/verify", { code: $("#code").value });
    location.replace("/");
  } catch (err) {
    msg(err.message);
    btn.disabled = false;
  }
});

$("#back").addEventListener("click", () => {
  $("#step-code").hidden = true;
  $("#step-email").hidden = false;
  msg("", false);
});
