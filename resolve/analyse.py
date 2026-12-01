# Analyse de la campagne : tableaux et graphiques à partir de resultats/resultats.csv.
# Usage (depuis la racine du projet) : python resolve/analyse.py
# Sorties dans resultats/analyse/ : tableaux en Markdown et en CSV, figures en PNG.

import csv
import json
import statistics as st
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from instance import Instance
from metrics import NOMS

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "resultats" / "analyse"
TAILLES = ("small", "medium", "large")
METHODES = ("glouton", "recuit", "cpsat")
NOMS_COURTS = {"teacher_presence_days": "Présence", "teacher_idle_slots": "Attente",
               "teacher_load_range": "Écart charge", "supervisor_group_breaks": "Ruptures",
               "distinct_jury_pairs": "Couples"}
POIDS = (5, 3, 2, 1, 1)
COULEURS = {"glouton": "#9aa5b1", "recuit": "#2f6fb0", "cpsat": "#d08a2e"}


def taille(nom):
    return nom.split("_")[0]


def lire_csv():
    with open(RACINE / "resultats" / "resultats.csv", encoding="utf-8") as f:
        lignes = list(csv.DictReader(f))
    for l in lignes:
        l["valid"] = l["valid"] == "True"
        l["dans_budget"] = l["valid"] and not l["stop_status"].startswith(("over_budget", "error"))
        l["crit"] = tuple(int(l[k]) for k in NOMS) if l["valid"] else None
        l["cout"] = sum(w * v for w, v in zip(POIDS, l["crit"])) if l["valid"] else None
    return lignes


def ecrire_tableau(nom, entete, lignes, titre):
    """Écrit un tableau en CSV et en Markdown."""
    with open(SORTIE / f"{nom}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(entete); w.writerows(lignes)
    md = [f"### {titre}", "", "| " + " | ".join(entete) + " |",
          "| " + " | ".join("---" for _ in entete) + " |"]
    md += ["| " + " | ".join(str(c) for c in l) + " |" for l in lignes]
    return "\n".join(md) + "\n"


# ---------- 1. Validité ----------

def tableau_validite(lignes):
    rangs = []
    for m in METHODES:
        for t in TAILLES:
            ls = [l for l in lignes if l["method"] == m and taille(l["instance_id"]) == t]
            if not ls:
                continue
            ok = {l["instance_id"] for l in ls if l["dans_budget"]}
            rangs.append([m, t, len(ls), sum(l["valid"] for l in ls),
                          sum(l["dans_budget"] for l in ls),
                          f"{100 * sum(l['dans_budget'] for l in ls) / len(ls):.0f} %",
                          f"{len(ok)} / {len({l['instance_id'] for l in ls})}"])
    return ecrire_tableau("validite",
                          ["Méthode", "Taille", "Exécutions", "Valides", "Valides dans le budget",
                           "Taux", "Instances résolues"],
                          rangs, "Validité des exécutions")


# ---------- 2. Valeurs par instance (recuit : médiane et étendue des graines) ----------

def par_instance(lignes):
    """instance -> méthode -> liste des vecteurs de critères (exécutions valides dans le budget)."""
    res = defaultdict(lambda: defaultdict(list))
    for l in lignes:
        if l["dans_budget"]:
            res[l["instance_id"]][l["method"]].append(l["crit"])
    return res


def mediane_vecteur(vecteurs):
    return tuple(st.median(v[i] for v in vecteurs) for i in range(5))


def tableau_instances(res):
    rangs = []
    for inst in sorted(res, key=lambda n: (TAILLES.index(taille(n)), n)):
        g = res[inst]["glouton"]
        r = res[inst]["recuit"]
        c = res[inst]["cpsat"]
        ligne = [inst]
        for i, k in enumerate(NOMS):
            ligne.append(g[0][i] if g else "-")
            if r:
                vals = [v[i] for v in r]
                ligne.append(f"{st.median(vals):g} [{min(vals)}-{max(vals)}]")
            else:
                ligne.append("-")
            ligne.append(c[0][i] if c else "-")
        rangs.append(ligne)
    entete = ["Instance"] + [f"{NOMS_COURTS[k]} {m}" for k in NOMS for m in ("G", "R méd. [min-max]", "CP")]
    return ecrire_tableau("par_instance", entete, rangs,
                          "Critères par instance (G = glouton, R = recuit sur 5 graines, CP = CP-SAT)")


# ---------- 3. Gains relatifs par rapport au glouton ----------

def gains(res):
    """(méthode, taille, critère) -> liste des variations relatives (%) par instance."""
    g = defaultdict(list)
    for inst, par_m in res.items():
        if not par_m["glouton"]:
            continue
        ref = par_m["glouton"][0]
        for m in ("recuit", "cpsat"):
            if not par_m[m]:
                continue
            val = mediane_vecteur(par_m[m])
            for i, k in enumerate(NOMS):
                if ref[i] > 0:
                    g[m, taille(inst), k].append(100 * (val[i] - ref[i]) / ref[i])
    return g


def tableau_gains(g, res):
    rangs = []
    for m in ("recuit", "cpsat"):
        for t in TAILLES:
            n = sum(1 for inst, pm in res.items() if taille(inst) == t and pm["glouton"] and pm[m])
            if n == 0:
                rangs.append([m, t, 0] + ["-"] * 5)
                continue
            rangs.append([m, t, n] + [f"{st.median(g[m, t, k]):+.0f} %" if g[m, t, k] else "-"
                                      for k in NOMS])
    return ecrire_tableau("gains", ["Méthode", "Taille", "Instances comparées"]
                          + [NOMS_COURTS[k] for k in NOMS], rangs,
                          "Variation médiane par rapport au glouton (négatif = meilleur)")


def figure_gains(g):
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), sharey=True)
    x = range(len(NOMS))
    for ax, t in zip(axes, TAILLES):
        for j, m in enumerate(("recuit", "cpsat")):
            vals = [st.median(g[m, t, k]) if g[m, t, k] else 0 for k in NOMS]
            ax.bar([i + (j - 0.5) * 0.38 for i in x], vals, width=0.36,
                   color=COULEURS[m], label="Recuit (médiane des graines)" if m == "recuit" else "CP-SAT")
        ax.axhline(0, color="black", linewidth=0.8)
        ax.set_xticks(list(x), [NOMS_COURTS[k] for k in NOMS], rotation=25, ha="right")
        ax.set_title(f"Instances {t}")
        ax.grid(axis="y", alpha=0.3)
    axes[0].set_ylabel("Variation médiane vs glouton (%)\nnégatif = meilleur")
    fig.suptitle("Effet de chaque méthode sur les cinq critères, par rapport au glouton")
    poignees, etiquettes = axes[0].get_legend_handles_labels()
    fig.legend(poignees, etiquettes, loc="upper center", ncol=2, fontsize=9, bbox_to_anchor=(0.5, 0.93))
    fig.tight_layout(rect=(0, 0, 1, 0.88))
    fig.savefig(SORTIE / "gains.png", dpi=160)
    plt.close(fig)


# ---------- 4. Coût pondéré par instance et stabilité du recuit ----------

def figure_couts(lignes):
    insts = sorted({l["instance_id"] for l in lignes},
                   key=lambda n: (TAILLES.index(taille(n)), n))
    fig, ax = plt.subplots(figsize=(13, 4.8))
    for i, inst in enumerate(insts):
        ref = [l["cout"] for l in lignes if l["instance_id"] == inst and l["method"] == "glouton" and l["dans_budget"]]
        if not ref:
            continue
        ref = ref[0]
        rec = [100 * l["cout"] / ref for l in lignes
               if l["instance_id"] == inst and l["method"] == "recuit" and l["dans_budget"]]
        cps = [100 * l["cout"] / ref for l in lignes
               if l["instance_id"] == inst and l["method"] == "cpsat" and l["dans_budget"]]
        if rec:
            med = st.median(rec)
            ax.errorbar(i - 0.15, med, yerr=[[med - min(rec)], [max(rec) - med]],
                        fmt="o", color=COULEURS["recuit"], capsize=3,
                        label="Recuit : médiane et étendue des 5 graines" if i == 0 else None)
        if cps:
            ax.plot(i + 0.15, cps[0], "s", color=COULEURS["cpsat"],
                    label="CP-SAT" if i == 0 else None)
    ax.axhline(100, color=COULEURS["glouton"], linestyle="--", label="Glouton (référence = 100)")
    ax.set_xticks(range(len(insts)), [n.replace("_", " ") for n in insts], rotation=60, ha="right", fontsize=8)
    ax.set_ylabel("Coût pondéré en % du glouton")
    fig.suptitle("Coût pondéré (5, 3, 2, 1, 1) par instance, relatif au glouton")
    ax.grid(axis="y", alpha=0.3)
    poignees, etiquettes = ax.get_legend_handles_labels()
    fig.legend(poignees, etiquettes, loc="upper center", ncol=3, fontsize=9, bbox_to_anchor=(0.5, 0.93))
    fig.tight_layout(rect=(0, 0, 1, 0.86))
    fig.savefig(SORTIE / "couts.png", dpi=160)
    plt.close(fig)


# ---------- 5. Charges individuelles des enseignants ----------

def charges(ligne):
    with open(RACINE / ligne["validation_file"], encoding="utf-8") as f:
        return json.load(f)["metrics"]["teacher_session_counts"]


def figure_charges(lignes, inst):
    choix = {}
    for m in METHODES:
        ls = [l for l in lignes if l["instance_id"] == inst and l["method"] == m and l["dans_budget"]]
        if ls:
            choix[m] = min(ls, key=lambda l: l["seed"] or "")      # graine 0 pour le recuit
    if not choix:
        return
    fig, axes = plt.subplots(1, len(choix), figsize=(4.3 * len(choix), 3.8), sharey=True)
    if len(choix) == 1:
        axes = [axes]
    for ax, (m, l) in zip(axes, choix.items()):
        c = charges(l)
        vals = sorted(c.values(), reverse=True)
        ax.bar(range(len(vals)), vals, color=COULEURS[m])
        titre = {"glouton": "Glouton", "recuit": "Recuit (graine 0)", "cpsat": "CP-SAT"}[m]
        ax.set_title(f"{titre}\nécart = {max(vals) - min(vals)}, inutilisés = {vals.count(0)}")
        ax.set_xlabel("Enseignants, du plus au moins chargé")
        ax.grid(axis="y", alpha=0.3)
    axes[0].set_ylabel("Nombre de séances")
    fig.suptitle(f"Charge individuelle des enseignants, {inst}")
    fig.tight_layout()
    fig.savefig(SORTIE / f"charges_{inst}.png", dpi=160)
    plt.close(fig)


# ---------- 6. Planning dessiné : présence des enseignants par jour ----------

def figure_presence(lignes, inst):
    """Carte enseignant x jour : nombre de séances. Glouton à gauche, recuit (graine 0) à droite."""
    instance = Instance(RACINE / "data" / f"{inst}.json")
    jours = instance.jours_pre + instance.jours_fin
    paires = []
    for m in ("glouton", "recuit"):
        ls = [l for l in lignes if l["instance_id"] == inst and l["method"] == m and l["dans_budget"]]
        if ls:
            paires.append((m, min(ls, key=lambda l: l["seed"] or "")))
    if len(paires) < 2:
        return
    fig, axes = plt.subplots(1, 2, figsize=(11, 0.28 * len(instance.enseignants) + 2), sharey=True)
    for ax, (m, l) in zip(axes, paires):
        with open(RACINE / l["solution_file"], encoding="utf-8") as f:
            sol = json.load(f)
        grille = [[0] * len(jours) for _ in instance.enseignants]
        idx_t = {t: i for i, t in enumerate(instance.enseignants)}
        idx_j = {j: i for i, j in enumerate(jours)}
        for s in sol["sessions"]:
            ts = {s["president_id"], s["examiner_id"]}
            if s["phase"] == "final":
                ts.add(instance.encadrant[s["student_id"]])
            for t in ts:
                grille[idx_t[t]][idx_j[s["day"]]] += 1
        ax.imshow(grille, cmap="Blues", aspect="auto", vmin=0)
        for i, ligne in enumerate(grille):
            for j, v in enumerate(ligne):
                if v:
                    ax.text(j, i, v, ha="center", va="center", fontsize=7,
                            color="white" if v >= 3 else "black")
        nb_jours = sum(1 for ligne in grille for v in ligne if v)
        ax.set_title(f"{'Glouton' if m == 'glouton' else 'Recuit (graine 0)'} : {nb_jours} jours de présence")
        ax.set_xticks(range(len(jours)), [f"{'P' if j in instance.jours_pre else 'F'}{j}" for j in jours])
        ax.set_xlabel("Jour (P = pré-soutenance, F = finale)")
        ax.axvline(len(instance.jours_pre) - 0.5, color="black", linewidth=1)
    axes[0].set_yticks(range(len(instance.enseignants)), instance.enseignants, fontsize=7)
    fig.suptitle(f"Séances par enseignant et par jour, {inst}")
    fig.tight_layout()
    fig.savefig(SORTIE / f"presence_{inst}.png", dpi=160)
    plt.close(fig)


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    lignes = lire_csv()
    res = par_instance(lignes)
    g = gains(res)

    rapport = ["# Analyse de la campagne", ""]
    rapport.append(tableau_validite(lignes))
    rapport.append(tableau_gains(g, res))
    rapport.append(tableau_instances(res))
    with open(SORTIE / "analyse.md", "w", encoding="utf-8") as f:
        f.write("\n".join(rapport))

    figure_gains(g)
    figure_couts(lignes)
    figure_charges(lignes, "medium_03")
    figure_presence(lignes, "small_01")
    print(f"Analyse écrite dans {SORTIE}")


if __name__ == "__main__":
    main()
