import { LANG, setLang, translateTree } from "./i18n.js";

const $ = (s) => document.querySelector(s);
document.documentElement.lang = LANG === "zh" ? "zh-CN" : "en";
translateTree(document.body);
$("#lang-toggle").textContent = LANG === "zh" ? "English" : "中文";
$("#lang-toggle").addEventListener("click", () => setLang(LANG === "zh" ? "en" : "zh"));

// Already signed in? Show the real app instead.
fetch("/api/me").then((r) => { if (r.ok) location.replace("/"); }).catch(() => {});

// Sections fade in as they scroll into view.
document.documentElement.classList.add("js");
if ("IntersectionObserver" in window) {
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) if (e.isIntersecting) { e.target.classList.add("seen"); io.unobserve(e.target); }
  }, { rootMargin: "0px 0px -8% 0px" });
  document.querySelectorAll(".reveal").forEach((el) => io.observe(el));
} else {
  document.querySelectorAll(".reveal").forEach((el) => el.classList.add("seen"));
}
