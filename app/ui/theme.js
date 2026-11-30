/* Define o tema antes de a página aparecer (evita piscar): escolha salva, senão o tema do Windows.
   Fica num arquivo à parte (e não inline no index.html) para o CSP poder proibir scripts inline. */
(function () {
  var saved = null;
  try { saved = localStorage.getItem("theme"); } catch (e) {}
  var dark = saved ? saved === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = dark ? "dark" : "light";
})();
