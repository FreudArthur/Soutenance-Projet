# Figures et tableaux de la partie libre, à partir de resultats/experiences/*.csv.
# Usage (depuis la racine du projet) : python resolve/experiences_analyse.py

import csv
import statistics as st
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RACINE = Path(__file__).resolve().parent.parent
DOSSIER = RACINE / "resultats" / "experiences"
INSTANCES = ("small_01", "medium_03", "large_01")
NOMS = ("teacher_presence_days", "teacher_idle_slots", "teacher_load_range",
        "supervisor_group_breaks", "distinct_jury_pairs")
POIDS = (5, 3, 2, 1, 1)
COULEURS = {"recuit": "#2f6fb0", "cpsat": "#d08a2e", "glouton": "#9aa5b1"}


def lire(nom):
    with open(DOSSIER / nom, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def campagne_60s():
    """Coût officiel médian du recuit de la campagne officielle (réglé pour 60 s), par instance."""
    with open(RACINE / "resultats" / "resultats.csv", encoding="utf-8") as f:
        ls = [l for l in csv.DictReader(f) if l["method"] == "recuit" and l["valid"] == "True"
              and not l["stop_status"].startswith("over")]
    par = defaultdict(list)
    for l in ls:
        par[l["instance_id"]].append(sum(w * int(l[k]) for w, k in zip(POIDS, NOMS)))
    return {i: st.median(v) for i, v in par.items()}


def figure_courbes():
    """Coût officiel du meilleur planning connu en fonction du temps, recuit contre CP-SAT."""
    lignes = lire("courbes_recuit.csv") + lire("courbes_cpsat.csv")
    ref60 = campagne_60s()
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.4))
    resume = []
    for ax, inst in zip(axes, INSTANCES):
        ls = [l for l in lignes if l["instance_id"] == inst]
        glouton = int(next(l["cost"] for l in ls if l["method"] == "glouton"))
        ax.axhline(glouton, color=COULEURS["glouton"], linestyle="--", label="Glouton")
        for m in ("recuit", "cpsat"):
            pts = sorted((float(l["seconds"]), int(l["cost"])) for l in ls
                         if l["method"] == m or l["method"].startswith(m + "_fin"))
            pts = [(max(t, 0.5), c) for t, c in pts]
            if m == "recuit":                   # meilleur coût connu à chaque instant
                xs, ys, best = [], [], glouton
                for t, c in pts:
                    best = min(best, c); xs.append(t); ys.append(best)
            else:
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            ax.step(xs, ys, where="post", color=COULEURS[m], linewidth=2,
                    label="Recuit réglé pour 20 min (graine 0)" if m == "recuit" else "CP-SAT, 20 min (1 thread)")
            # valeurs à 60 s et à la fin, pour le tableau
            a60 = [y for x, y in zip(xs, ys) if x <= 60]
            resume.append((inst, m, a60[-1] if a60 else glouton, ys[-1] if ys else glouton))
        bornes = [(float(l["seconds"]), float(l["cp_bound"])) for l in ls
                  if l["method"].startswith("cpsat") and l["cp_bound"] not in ("", None)]
        if bornes:
            ax.step([max(t, 0.5) for t, _ in bornes], [max(b, 0) for _, b in bornes], where="post",
                    color=COULEURS["cpsat"], linestyle=":", linewidth=1.5,
                    label="Borne inférieure prouvée par CP-SAT")
        if inst in ref60:
            ax.plot([60], [ref60[inst]], marker="*", markersize=15, color=COULEURS["recuit"],
                    markeredgecolor="black", linestyle="none",
                    label="Recuit réglé pour 60 s (campagne, médiane des 5 graines)")
        ax.axvline(60, color="black", linewidth=0.8, alpha=0.5)
        ax.text(66, 0.03 * glouton, "60 s", fontsize=8, va="bottom")
        ax.set_xscale("log")
        ax.set_xlim(0.5, 1300)
        ax.set_ylim(bottom=0)
        ax.set_title(inst)
        ax.set_xlabel("Temps écoulé (s, échelle log)")
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("Coût officiel (5, 3, 2, 1, 1)")
    poignees, etiquettes = axes[0].get_legend_handles_labels()
    fig.legend(poignees, etiquettes, loc="upper center", ncol=3, fontsize=9, bbox_to_anchor=(0.5, 0.94))
    fig.suptitle("Qualité du meilleur planning en fonction du temps, 20 minutes par instance")
    fig.tight_layout(rect=(0, 0, 1, 0.84))
    fig.savefig(DOSSIER / "courbes_temps.png", dpi=160)
    plt.close(fig)
    return resume


def figure_poids():
    """Compromis présence / écart de charge selon les poids du recuit."""
    lignes = lire("poids.csv")
    jeux = list(dict.fromkeys(l["weights"] for l in lignes))
    couleurs = ["#2f6fb0", "#3a9e6a", "#d08a2e", "#b8433c"]
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.4))
    medianes = defaultdict(dict)
    for ax, inst in zip(axes, INSTANCES):
        for jeu, coul in zip(jeux, couleurs):
            ls = [l for l in lignes if l["instance_id"] == inst and l["weights"] == jeu]
            x = [int(l["teacher_presence_days"]) for l in ls]
            y = [int(l["teacher_load_range"]) for l in ls]
            ax.scatter(x, y, color=coul, alpha=0.45, s=30)
            mx, my = st.median(x), st.median(y)
            ax.scatter([mx], [my], color=coul, s=130, edgecolor="black", label=jeu)
            medianes[inst][jeu] = [st.median(int(l[k]) for l in ls) for k in NOMS]
        ax.set_title(inst)
        ax.set_xlabel("Jours de présence (moins = mieux)")
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("Écart de charge (moins = mieux)")
    poignees, etiquettes = axes[0].get_legend_handles_labels()
    fig.legend(poignees, etiquettes, loc="upper center", ncol=4, fontsize=9, bbox_to_anchor=(0.5, 0.93))
    fig.suptitle("Recuit de 60 s avec quatre jeux de poids : gros points = médiane des 3 graines")
    fig.tight_layout(rect=(0, 0, 1, 0.86))
    fig.savefig(DOSSIER / "poids.png", dpi=160)
    plt.close(fig)
    return medianes


def main():
    resume = figure_courbes()
    medianes = figure_poids()
    md = ["# Partie libre : résumé", "", "## Meilleur coût officiel à 60 s et après 20 min", "",
          "| Instance | Méthode | À 60 s | Après 20 min |", "| --- | --- | --- | --- |"]
    md += [f"| {i} | {m} | {a} | {b} |" for i, m, a, b in resume]
    md += ["", "## Poids : médianes des 3 graines", "",
           "| Instance | Poids | " + " | ".join(NOMS) + " | Coût officiel |",
           "| --- | --- | " + " | ".join("---" for _ in NOMS) + " | --- |"]
    for inst, par_jeu in medianes.items():
        for jeu, v in par_jeu.items():
            md.append(f"| {inst} | {jeu} | " + " | ".join(f"{x:g}" for x in v)
                      + f" | {sum(w * x for w, x in zip(POIDS, v)):g} |")
    (DOSSIER / "resume.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Figures et résumé écrits dans {DOSSIER}")


if __name__ == "__main__":
    main()
