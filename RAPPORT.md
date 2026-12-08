# RAPPORT DevSecOps · NexaNotes

**Nom(s) :** Selssabila Kiouaz
**Dépôt GitHub :** https://github.com/2208se/nexanotes
**Dossier des captures :** https://github.com/2208se/nexanotes/tree/main/screenshots

---

## Jour 1 · Pipeline CI, SAST et secrets

- **Lien de la première exécution verte :** https://github.com/2208se/nexanotes/actions/runs/47832620264 (job `build-test`, 48 s, succès)

- **Capture de la protection de branche :** [`screenshots/01-protection-branche-main.png`](https://github.com/2208se/nexanotes/blob/main/screenshots/01-protection-branche-main.png)
  Règle sur `main` : pull request obligatoire, status checks obligatoires, push forcés bloqués, suppressions restreintes.

  ![Protection de la branche main](screenshots/01-protection-branche-main.png)

  Preuve du blocage : un push direct vers `main` est refusé (GH013, check `build-test` attendu) : [`screenshots/02-push-direct-refuse.png`](https://github.com/2208se/nexanotes/blob/main/screenshots/02-push-direct-refuse.png)

  ![Push direct vers main refusé (GH013)](screenshots/02-push-direct-refuse.png)

- **Findings Semgrep (règle, fichier:ligne, décision, justification) :**
  Premier scan : 4 findings bloquants (sévérité ERROR), 57 règles exécutées sur 5 fichiers : [`screenshots/04-semgrep-echec-initial.png`](https://github.com/2208se/nexanotes/blob/main/screenshots/04-semgrep-echec-initial.png)

  | Règle | Fichier:ligne | Décision | Justification |
  |---|---|---|---|
  | `tainted-sql-string` | `app/routes.py` (route `/notes/search`), ligne à compléter | Corrigé | L'entrée utilisateur était concaténée dans la requête SQL (injection SQL). Remplacée par une requête paramétrée : `db.execute("SELECT * FROM notes WHERE title LIKE ? ORDER BY id", (f"%{q}%",))`. |
  | `rules.sqli-string-concat` (règle personnalisée de `rules/`) | `app/routes.py` (route `/notes/search`), ligne à compléter | Corrigé | Même cause : construction de SQL par concaténation. Supprimée par la requête paramétrée. |
  | Autres findings (2 restants sur les 4) | À compléter (SARIF ou Security → Code scanning) | À compléter | À compléter |

  Correction complémentaire : l'import YAML (`/notes/import`) utilise désormais `yaml.safe_load` (erreur YAML → réponse 400, contenu vérifié comme liste).
  Tests ajoutés : la charge `x' OR '1'='1` ne renvoie pas toutes les notes ; un YAML invalide donne une réponse 400. Résultat local : 8 tests passés.

  ![Échec initial Semgrep](screenshots/04-semgrep-echec-initial.png)

- **Findings Gitleaks (règle, fichier, décision, justification) :**

  | Règle | Fichier:ligne | Décision | Justification |
  |---|---|---|---|
  | `generic-api-key` (`PAPERVAULT_API_KEY`) | `app/config.py:8` (commit `20fad745d12d…`) | Clé révoquée (simulation du TP), retirée du code, finding historique ignoré dans `.gitleaksignore` | La clé était codée en dur. Elle est maintenant lue depuis la variable d'environnement `PAPERVAULT_API_KEY`. Elle reste dans l'historique Git (non réécrit) : l'exception est limitée à l'empreinte `20fad745d12dca246facc43c7edb8213188b4191:app/config.py:generic-api-key:8`, avec un commentaire explicatif. |

  Choix techniques : `fetch-depth: 0` pour que Gitleaks analyse tout l'historique (un secret supprimé du dernier état reste détectable) ; `--redact` pour ne pas réafficher la valeur du secret dans les logs.
  Capture : [`screenshots/03-gitleaks-echec-initial.png`](https://github.com/2208se/nexanotes/blob/main/screenshots/03-gitleaks-echec-initial.png)

  ![Échec initial Gitleaks](screenshots/03-gitleaks-echec-initial.png)

- **Pull request et validation finale :**
  La PR n°2 (`feat/security-scans`) a d'abord échoué sur `sast` et `secrets` alors que `build-test` était vert ([`screenshots/05-pr-premiere-execution-echec.png`](https://github.com/2208se/nexanotes/blob/main/screenshots/05-pr-premiere-execution-echec.png)). Après corrections du code et traitement de l'empreinte historique, les trois jobs sont passés au vert (exécution #6), la PR a été fusionnée et l'exécution #7 sur `main` a réussi en 39 s ([`screenshots/06-historique-executions-final-vert.png`](https://github.com/2208se/nexanotes/blob/main/screenshots/06-historique-executions-final-vert.png)).

  ![PR n°2 : première exécution en échec](screenshots/05-pr-premiere-execution-echec.png)

  ![Historique des exécutions, final vert sur main](screenshots/06-historique-executions-final-vert.png)

---

## Jour 2 · Dépendances, image et IaC

*Pas encore réalisé : aucune donnée disponible pour cette section.*

- **Nombre de CVE HIGH/CRITICAL avant / après (`trivy fs`, `trivy image`) :** À compléter
- **Exceptions déclarées (`.trivyignore`) et justification :** À compléter
- **Contrôles Checkov en échec avant / après, suppressions justifiées :** À compléter

---

## Jour 3 · DAST, SBOM et pipeline complet

*Pas encore réalisé : aucune donnée disponible pour cette section.*

- **Alertes ZAP avant / après :** À compléter
- **SBOM : nombre de composants, dont transitifs ; composant le plus surprenant :** À compléter
- **Branche piège : quel job a arrêté chaque faille ?** À compléter
- **Mini-audit : non-conformités trouvées et corrections proposées :** À compléter

---

## Annexe · Liens directs des captures

1. [Protection de la branche main](https://github.com/2208se/nexanotes/blob/main/screenshots/01-protection-branche-main.png)
2. [Push direct vers main refusé (GH013)](https://github.com/2208se/nexanotes/blob/main/screenshots/02-push-direct-refuse.png)
3. [Échec initial Gitleaks](https://github.com/2208se/nexanotes/blob/main/screenshots/03-gitleaks-echec-initial.png)
4. [Échec initial Semgrep](https://github.com/2208se/nexanotes/blob/main/screenshots/04-semgrep-echec-initial.png)
5. [PR n°2 : première exécution en échec](https://github.com/2208se/nexanotes/blob/main/screenshots/05-pr-premiere-execution-echec.png)
6. [Historique des exécutions, final vert sur main](https://github.com/2208se/nexanotes/blob/main/screenshots/06-historique-executions-final-vert.png)
