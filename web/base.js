/* Outils communs aux tableaux de bord : appels, icônes, formats, messages. */
import { ICONES } from "./icones.js";

const JETON = document.querySelector('meta[name="jeton"]').content;

export const $ = (selecteur, racine = document) => racine.querySelector(selecteur);
export const $$ = (selecteur, racine = document) => [...racine.querySelectorAll(selecteur)];

/** Neutralise un texte venu de l'extérieur avant de l'insérer dans du HTML. */
export function h(texte) {
  return String(texte ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

export function ic(nom, titre = "") {
  const role = titre ? `role="img" aria-label="${h(titre)}"` : 'aria-hidden="true"';
  return `<svg class="ic" viewBox="0 0 24 24" ${role}>${ICONES[nom] || ""}</svg>`;
}

/** N'accepte que les vrais liens web : jamais de javascript: venu d'une annonce. */
export function lien(url) {
  try {
    const u = new URL(url);
    return u.protocol === "https:" || u.protocol === "http:" ? h(u.href) : "";
  } catch { return ""; }
}

async function appel(chemin, options) {
  let reponse;
  try {
    reponse = await fetch(chemin, { cache: "no-store", ...options });
  } catch {
    throw new Error("Le programme ne répond plus. Est-il toujours lancé ?");
  }
  const donnees = await reponse.json().catch(() => ({}));
  if (!reponse.ok || donnees.ok === false) throw new Error(donnees.erreur || `Erreur ${reponse.status}`);
  return donnees;
}

export const lire = (chemin) => appel(chemin);
export const agir = (chemin, corps = {}) => appel(chemin, {
  method: "POST",
  headers: { "Content-Type": "application/json", "X-Tableau": JETON },
  body: JSON.stringify(corps),
});

export function dire(texte, erreur = false) {
  let zone = $("#messages");
  if (!zone) {
    zone = document.createElement("div");
    zone.id = "messages";
    zone.setAttribute("role", "status");
    document.body.append(zone);
  }
  const m = document.createElement("div");
  m.className = `message${erreur ? " erreur" : ""}`;
  m.innerHTML = `${ic(erreur ? "circle-x" : "circle-check")}<span>${h(texte)}</span>`;
  zone.append(m);
  setTimeout(() => m.remove(), erreur ? 8000 : 4000);
}

/** Exécute une action en bloquant son bouton, et affiche l'erreur éventuelle. */
export async function avecBouton(bouton, action) {
  bouton.disabled = true;
  bouton.classList.add("tourne");
  try { return await action(); } catch (e) { dire(e.message, true); } finally {
    bouton.disabled = false;
    bouton.classList.remove("tourne");
  }
}

const EUR = new Intl.NumberFormat("fr-FR", { style: "currency", currency: "EUR", maximumFractionDigits: 0 });
export const euros = (v) => (v == null ? "–" : EUR.format(v));
export const nombre = (v, decimales = 0) => (v == null ? "–" : new Intl.NumberFormat("fr-FR", { maximumFractionDigits: decimales }).format(v));

export function ilya(secondes) {
  if (!secondes) return "jamais";
  const s = Math.max(0, Date.now() / 1000 - secondes);
  if (s < 60) return "à l'instant";
  if (s < 3600) return `il y a ${Math.floor(s / 60)} min`;
  if (s < 86400) return `il y a ${Math.floor(s / 3600)} h`;
  return `il y a ${Math.floor(s / 86400)} j`;
}

export function etat(genre, mot) {
  const icone = { bon: "circle-check", alerte: "triangle-alert", grave: "circle-x", neutre: "circle-dot" }[genre];
  return `<span class="etat ${genre}">${ic(icone)}${h(mot)}</span>`;
}

/** Pose les largeurs en pourcentage : la politique de contenu interdit style="". */
export function largeurs(racine = document) {
  for (const e of $$("[data-largeur]", racine)) e.style.width = `${Math.min(100, Math.max(0, +e.dataset.largeur))}%`;
}

export function icones(racine = document) {
  for (const e of $$("[data-ic]", racine)) e.outerHTML = ic(e.dataset.ic);
}
icones();
