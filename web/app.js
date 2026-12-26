import { $, h, ic, lire, agir, avecBouton, dire, etat, ilya, nombre } from "./base.js";

let donnees = null;
let ecartsSeuls = false;
const ouverts = new Set();
const pluriel = (n, mot) => `${n} ${mot}${n > 1 ? "s" : ""}`;
const mot = (v) => (v === "ferme" ? "fermé" : v);

function dessiner(d) {
  donnees = d;
  const flux = d.flux, ok = flux.filter((f) => f.ok).length, ecarts = flux.length - ok;
  $("#resume").innerHTML = !flux.length ? etat("neutre", "Pas encore testé") : ecarts ? etat("alerte", pluriel(ecarts, "écart")) : etat("bon", "Tout est conforme");
  $("#suivre").setAttribute("aria-pressed", d.suivi);
  $("#demo").hidden = !d.demo;
  $("#pannes").innerHTML = d.pannes.map((p) => `<button class="bouton" data-panne="${h(p.id)}" aria-pressed="${p.active}">${h(p.nom)}</button>`).join("");

  const testees = d.machines.filter((m) => m.etat !== "neutre"), bonnes = testees.filter((m) => m.etat === "bon").length;
  const tests = d.rapports.reduce((s, r) => s + r.total, 0), justes = d.rapports.reduce((s, r) => s + r.ok, 0);
  $("#chiffres").innerHTML = [
    ["Flux conformes", flux.length ? `${ok} / ${flux.length}` : "–", "ouverts ou fermés comme prévu"],
    ["Machines conformes", testees.length ? `${bonnes} / ${testees.length}` : "–", "d'après leurs flux"],
    [d.liaison.nom, d.liaison.mot, "déduit des réponses de l'autre site"],
    ["Temps de réponse", d.liaison.ms == null ? "–" : `${nombre(d.liaison.ms)} ms`, "vers l'autre site, valeur médiane"],
    ["Scripts PowerShell", tests ? `${justes} / ${tests}` : "–", tests ? "vérifications conformes" : "aucun rapport reçu"],
  ].map(([n, v, note]) => `<div><dt>${h(n)}</dt><dd class="valeur">${h(v)}</dd><dd class="note">${h(note)}</dd></div>`).join("");
  $("#date").textContent = d.date ? `Testé ${ilya(d.date)}` : "";

  const site = (id) => {
    const s = d.sites.find((x) => x.id === id);
    return `<article class="site"><h3>${h(s.nom)}</h3><p class="reseaux">${pluriel(s.reseaux.length, "réseau").replace("réseaus", "réseaux")} : VLAN ${s.reseaux.map((r) => h(r.vlan)).join(", ")}</p>
      <ul>${d.machines.filter((m) => m.site === id).map((m) => `<li><b>${h(m.nom)}</b>${etat(m.etat, m.mot)}<span class="role">${h(m.role)}</span><span class="adresse">${h(m.adresse)}</span></li>`).join("")}</ul></article>`;
  };
  const l = d.liaison;
  $("#sites").innerHTML = `${site(l.de)}<div class="liaison ${h(l.etat)}"><div>${ic("lock")}<b>${h(l.nom)}</b>${etat(l.etat, l.mot)}</div></div>${site(l.vers)}`;

  tableauFlux();
  rapports(d.rapports);

  $("#legende").textContent = d.passages.length ? `${pluriel(d.passages.length, "passage")} depuis le lancement` : "";
  $("#passages").innerHTML = d.passages.map((p) => {
    const heure = new Date(p.date * 1000).toLocaleTimeString("fr-FR"), texte = `${heure} : ${p.ok} sur ${p.total}`;
    return `<li class="${p.ok < p.total ? "ecart" : ""}" title="${texte}"><i data-hauteur="${(p.ok / p.total) * 100}"></i><span class="lecteur">${texte}</span></li>`;
  }).join("");
  for (const e of document.querySelectorAll("[data-hauteur]")) e.style.height = `${e.dataset.hauteur}%`;
}

function tableauFlux() {
  const lignes = donnees.flux.filter((f) => !ecartsSeuls || !f.ok);
  $("#ecarts").setAttribute("aria-pressed", ecartsSeuls);
  $("#flux").innerHTML = !donnees.flux.length ? `<div class="vide"><h2>Aucun test lancé</h2><p>« Vérifier » ouvre une connexion vers chaque port décrit dans <code>infra.json</code>, puis la referme.</p></div>`
    : !lignes.length ? `<div class="vide"><h2>Aucun écart</h2><p>Les ${donnees.flux.length} flux répondent comme prévu.</p></div>`
    : `<table><thead><tr><th>Machine</th><th>Service</th><th class="nombre">Port</th><th>Attendu</th><th>Obtenu</th><th class="nombre">Délai</th><th>Résultat</th></tr></thead><tbody>${lignes.map((f) => `<tr class="${f.ok ? "" : "ecart"}">
      <td>${h(f.machine)}</td><td>${h(f.service)}</td><td class="nombre">${h(f.port)}</td><td class="etiquette">attendu ${h(mot(f.attendu))}</td><td class="etiquette">${h(f.obtenu)}</td>
      <td class="nombre">${f.ms == null ? "–" : `${nombre(f.ms)} ms`}</td><td>${f.ok ? etat("bon", "Conforme") : etat("grave", "Écart")}</td></tr>`).join("")}</tbody></table>`;
}

function rapports(liste) {
  const cle = (r) => `${r.titre}|${r.machine}`;
  $("#rapports").innerHTML = !liste.length
    ? `<div class="vide"><h2>Aucun rapport</h2><p>Lancez un script de <code>scripts/</code> sur un serveur, puis copiez son fichier JSON dans <code>resultats/</code>.</p></div>`
    : liste.map((r) => `<details class="rapport" data-cle="${h(cle(r))}" ${ouverts.has(cle(r)) ? "open" : ""}><summary>${ic("chevron-down")}<b>${h(r.titre)}</b><span class="second">${h(r.machine)}</span>
      ${r.erreur ? etat("grave", "Illisible") : r.ok === r.total ? etat("bon", `${r.ok} sur ${r.total}`) : etat("alerte", `${r.ok} sur ${r.total}`)}<span class="discret">${r.date ? ilya(r.date) : h(r.fichier)}</span></summary>
      ${r.erreur ? `<p class="second">${h(r.erreur)}</p>` : `<div class="defile"><table><thead><tr><th>Vérification</th><th>Attendu</th><th>Obtenu</th><th>Résultat</th></tr></thead><tbody>${r.tests.map((t) => `<tr><td>${h(t.nom)}</td><td>${h(t.attendu)}</td><td>${h(t.obtenu)}</td><td>${t.ok ? etat("bon", "Conforme") : etat("grave", "Écart")}</td></tr>`).join("")}</tbody></table></div>`}</details>`).join("");
  for (const e of document.querySelectorAll(".rapport")) e.ontoggle = () => ouverts[e.open ? "add" : "delete"](e.dataset.cle);
}

$("#verifier").onclick = (e) => avecBouton(e.currentTarget, async () => dessiner(await agir("/api/verifier")));
$("#suivre").onclick = (e) => avecBouton(e.currentTarget, async () => {
  const d = await agir("/api/suivre", { actif: !donnees.suivi });
  dessiner(d);
  dire(d.suivi ? "Un passage par minute." : "Suivi arrêté.");
});
$("#ecarts").onclick = () => { ecartsSeuls = !ecartsSeuls; tableauFlux(); };
$("#pannes").onclick = (e) => {
  const b = e.target.closest("[data-panne]");
  if (b) avecBouton(b, async () => dessiner(await agir("/api/panne", { id: b.dataset.panne })));
};

const rafraichir = () => lire("/api/etat").then(dessiner);
rafraichir().catch((e) => dire(e.message, true));
setInterval(() => { if (!document.hidden && donnees) rafraichir().catch(() => { $("#resume").innerHTML = etat("grave", "Programme arrêté"); }); }, 5000);
