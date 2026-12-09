# RAPPORT DevSecOps · NexaNotes

**Nom :** Selssabila Kiouaz  
**Dépôt GitHub :** https://github.com/2208se/nexanotes  
**Dossier des captures :** https://github.com/2208se/nexanotes/tree/main/screenshots



---

## Jour 1 · Pipeline CI, SAST et secrets

### 1. Première exécution et protection de branche

- **Première exécution verte :** [build-test — run 47832620264](https://github.com/2208se/nexanotes/actions/runs/47832620264) (48 s, succès).
- La branche `main` est protégée : pull request obligatoire, status checks obligatoires, push forcés bloqués et suppressions restreintes.
- Un push direct vers `main` a été refusé par GitHub avec l'erreur `GH013`, confirmant l'application de la règle.

Captures :

![Protection de la branche main](screenshots/01-protection-branche-main.png)

![Push direct vers main refusé](screenshots/02-push-direct-refuse.png)

### 2. Analyse SAST avec Semgrep

Le premier scan a exécuté 57 règles sur 5 fichiers et détecté **4 findings bloquants de sévérité ERROR**.

| Règle | Fichier / emplacement | Décision | Justification |
|---|---|---|---|
| `tainted-sql-string` | `app/routes.py`, route `/notes/search` | Corrigé | La donnée utilisateur était concaténée dans la requête SQL. La requête a été remplacée par une requête paramétrée. |
| `rules.sqli-string-concat` | `app/routes.py`, route `/notes/search` | Corrigé | La règle personnalisée signalait la même construction SQL par concaténation, supprimée par la requête paramétrée. |
| Finding 3 | Détail à reprendre du SARIF initial | À confirmer | Le détail exact n'est pas présent dans les éléments conservés dans le rapport. Ne pas inventer le nom de règle ou la ligne. |
| Finding 4 | Détail à reprendre du SARIF initial | À confirmer | Le détail exact n'est pas présent dans les éléments conservés dans le rapport. Ne pas inventer le nom de règle ou la ligne. |

Correction SQL appliquée :

```python
db.execute(
    "SELECT * FROM notes WHERE title LIKE ? ORDER BY id",
    (f"%{q}%",)
)
```

L'import YAML de la route `/notes/import` a également été sécurisé avec `yaml.safe_load`. Les erreurs YAML renvoient une réponse 400 et le contenu importé est vérifié comme étant une liste.

Des tests ont été ajoutés : le payload SQL `x' OR '1'='1` ne permet pas de récupérer toutes les notes et un YAML invalide renvoie une réponse 400. **Résultat local : 8 tests passés.**

Capture :

![Échec initial Semgrep](screenshots/04-semgrep-echec-initial.png)

### 3. Analyse des secrets avec Gitleaks

| Règle | Fichier / emplacement | Décision | Justification |
|---|---|---|---|
| `generic-api-key` (`PAPERVAULT_API_KEY`) | `app/config.py:8`, commit `20fad745d12d…` | Clé révoquée (simulation du TP), code corrigé, finding historique ignoré de façon ciblée | La clé était codée en dur. L'application lit désormais `PAPERVAULT_API_KEY` depuis une variable d'environnement. Le secret reste dans l'historique Git, qui n'a pas été réécrit. Une exception limitée à son empreinte exacte est documentée dans `.gitleaksignore`. |

Empreinte ignorée :

```text
20fad745d12dca246facc43c7edb8213188b4191:app/config.py:generic-api-key:8
```

Le scan utilise `fetch-depth: 0` pour analyser l'historique complet et `--redact` pour éviter d'afficher la valeur du secret dans les logs.

Capture :

![Échec initial Gitleaks](screenshots/03-gitleaks-echec-initial.png)

### 4. Pull request et validation

La PR n°2 (`feat/security-scans`) a d'abord échoué sur `sast` et `secrets`, alors que `build-test` était vert. Après correction du code et traitement ciblé de l'empreinte historique, les jobs sont passés au vert. La PR a été fusionnée et l'exécution #7 sur `main` a réussi en 39 s.

Captures :

![Première exécution de la PR en échec](screenshots/05-pr-premiere-execution-echec.png)

![Historique des exécutions finales vertes](screenshots/06-historique-executions-final-vert.png)

---

## Jour 2 · Dépendances, image Docker et infrastructure as code

### TP3 · Dépendances, image et politique de sécurité

#### 1. Scan des dépendances avec Trivy (SCA)

Un job `sca` a été ajouté au pipeline GitHub Actions pour analyser les dépendances avec Trivy (`scan-type: fs`). Le scan cible les vulnérabilités `HIGH` et `CRITICAL`, ignore celles qui ne disposent pas encore de correctif (`ignore-unfixed: true`) et bloque le pipeline en cas de finding (`exit-code: "1"`).

| État | Vulnérabilités | Détail |
|---|---:|---|
| Avant correction | 6 | 5 HIGH, 1 CRITICAL |
| Après correction | 0 | Aucune vulnérabilité HIGH ou CRITICAL détectée |

Les dépendances vulnérables ont été mises à jour dans `requirements.txt`, notamment Flask, Werkzeug, PyYAML, Requests, urllib3 et Gunicorn. Les tests de l'application ont ensuite été exécutés pour vérifier l'absence de régression.

Captures :

![Échec initial du scan SCA](screenshots/SCA%20fail%20.png)

![Scan SCA réussi](screenshots/SCA%20success.png)

#### 2. Scan de l'image Docker

Un job `image-scan` construit l'image Docker puis lance Trivy avec les scanners `vuln,misconfig,secret`.

| État | Vulnérabilités | Détail |
|---|---:|---|
| Avant correction | 128 | 126 HIGH, 2 CRITICAL |
| Après correction | 0 | Aucune vulnérabilité HIGH ou CRITICAL détectée |

L'image a été reconstruite après les corrections. Les dossiers `infra/` et `k8s/` ont été exclus du contexte de construction via `.dockerignore`, afin que l'analyse de l'image ne scanne pas les fichiers IaC du dépôt.

Captures :

![Échec initial du scan de l’image](screenshots/Image%20scan%20fail%20PR.png)

![Scan de l’image réussi](screenshots/image%20scan%20success.png)

#### 3. Politique de sécurité

Le fichier `SECURITY-POLICY.md` formalise les règles suivantes :
- Les vulnérabilités CRITICAL et HIGH sont bloquantes dans le pipeline.
- Les vulnérabilités MEDIUM et LOW sont suivies et corrigées selon leur priorité.
- Toute exception doit être justifiée, associée à un responsable et à un ticket, et comporter une date d'expiration.
- Les scans de sécurité ne doivent pas être désactivés pour contourner un résultat bloquant.

#### 4. Durcissement du Dockerfile

Le Dockerfile a été durci :
- image de base `python:3.12-slim` ;
- construction multi-étapes avec une étape `builder` pour installer les dépendances ;
- exécution avec un utilisateur non privilégié (`UID 10001`) ;
- copie des dépendances depuis l'étape de construction vers l'image finale.

Le fichier `.dockerignore` exclut notamment `.git`, `.venv`, `tests/`, les fichiers `*.db` et `.env`, ainsi que `infra/` et `k8s/`. La construction de l'image a réussi.

#### 5. Exception datée

`.trivyignore` contient un exemple d'exception hypothétique commenté pour `CVE-2024-34069`, dans le cas où la migration vers Flask 3 n'aurait pas été possible. La justification, le responsable, le ticket et la date d'expiration y sont documentés. Cette exception reste inactive puisque les dépendances vulnérables ont été mises à jour.

#### 6. Bilan TP3

| Élément | Résultat |
|---|---|
| Job `sca` | Réussi après correction |
| Job `image-scan` | Réussi après correction |
| Vulnérabilités SCA HIGH/CRITICAL | 6 avant → 0 après |
| Vulnérabilités image HIGH/CRITICAL | 128 avant → 0 après |
| Dockerfile | Multi-stage, utilisateur non-root UID 10001 |
| `.dockerignore` | Ajouté |
| Politique | `SECURITY-POLICY.md` |
| Exception documentée | Exemple inactif dans `.trivyignore` |

### TP4 · Scans IaC bloquants avec Checkov

#### 1. Résultats initiaux

Checkov a été installé localement et exécuté sur Terraform et Kubernetes.

```powershell
pip install checkov
checkov -d infra/ --compact
checkov -d k8s/ --framework kubernetes --compact
```

| Périmètre | Contrôles réussis avant correction | Contrôles en échec avant correction |
|---|---:|---:|
| `infra/` (Terraform) | 9 | 12 |
| `k8s/` (Kubernetes) | 71 | 19 |

Capture :

![Résultats Terraform initiaux](screenshots/terraform%20scan%20results.png)

#### 2. Ajout du job `iac`

Un job `iac` a été ajouté au workflow GitHub Actions. Il installe Checkov et exécute l'analyse des dossiers `infra/` et `k8s/`. Le job a d'abord échoué sur les configurations non conformes, puis a été corrigé.

Capture :

![Échec initial du job IaC](screenshots/iac%20fail.png)

#### 3. Corrections Terraform

Les ressources Terraform ont été corrigées :
- accès SSH limité à la variable `admin_cidr` ;
- description définie pour chaque règle du groupe de sécurité ;
- trafic sortant limité au HTTPS (TCP/443) ;
- suppression de l'ACL `public-read` du bucket S3 ;
- blocage des ACL et politiques publiques ;
- chiffrement par défaut avec une clé KMS et rotation activée ;
- versioning activé ;
- règle de cycle de vie configurée ;
- journalisation des accès activée.

Le résultat final combiné a affiché **50 contrôles Terraform réussis et 0 échec**.

Capture :

![Résultats Terraform après correction](screenshots/terraform%20scan%20result%202.png)

#### 4. Durcissement Kubernetes

Le Deployment `nexanotes` a été renforcé en visant le profil `restricted` des Pod Security Standards :
- `privileged: false` ;
- `allowPrivilegeEscalation: false` ;
- `runAsNonRoot: true` avec UID `10001` ;
- `readOnlyRootFilesystem: true` ;
- `capabilities.drop: [ALL]` ;
- seccomp `RuntimeDefault` ;
- requests et limits CPU/mémoire ;
- sondes `readinessProbe` et `livenessProbe` ;
- image versionnée (`nexanotes:1.0`) et `imagePullPolicy: Always` ;
- automontage du token du ServiceAccount désactivé.

Une `NetworkPolicy` sélectionne les pods `app=nexanotes` et autorise l'ingress TCP/5000 depuis les pods du même namespace. Le scan Kubernetes final a passé tous les contrôles affichés.

Capture :

![Résultats du scan Kubernetes](screenshots/kubernetes%20scan%20result.png)

#### 5. Exceptions documentées dans `.checkov.yaml`

| Contrôle | Justification | Ticket |
|---|---|---|
| `CKV2_AWS_62` | Aucun workflow événementiel n'est défini pour ce bucket d'exports pédagogique. | `NEXANOTES-SEC-001` |
| `CKV_AWS_144` | La réplication inter-régions est hors périmètre du laboratoire éducatif mono-région. | `NEXANOTES-SEC-002` |
| `CKV2_AWS_5` | Le groupe de sécurité d'exemple n'est associé à aucune instance EC2 ni interface réseau dans ce laboratoire. | `NEXANOTES-SEC-003` |
| `CKV_K8S_43` | Le TP demande une image versionnée ; aucun digest de registre n'est fourni dans ce laboratoire. | `NEXANOTES-SEC-004` |

#### 6. Résultat final et bilan TP4

La commande combinée a été exécutée :

```powershell
checkov -d infra/ -d k8s/ --compact
```

Le résultat Terraform affiché indique **50 contrôles réussis et 0 échec**. Le scan Kubernetes final a également passé tous les contrôles affichés. Le job `iac` est passé au vert et a été ajouté aux status checks obligatoires de `main`.

Capture :

![Job IaC réussi](screenshots/iac%20success.png)

| Élément | Avant | Après |
|---|---|---|
| Contrôles Terraform en échec | 12 | 0 |
| Contrôles Kubernetes en échec | 19 | 0 contrôle en échec parmi les résultats finaux affichés |
| Groupe de sécurité AWS | SSH ouvert à tous et egress trop large | SSH limité à `admin_cidr`, egress HTTPS |
| Bucket S3 | ACL publique et protections manquantes | Accès public bloqué, KMS, versioning, cycle de vie et logs |
| Deployment Kubernetes | Configuration initiale non durcie | Profil de sécurité renforcé et probes |
| NetworkPolicy | Absente | Ajoutée |
| Exceptions Checkov | Non documentées | 4 exceptions justifiées dans `.checkov.yaml` |
| Job `iac` | Échec initial | Vert et obligatoire sur `main` |

---

## Jour 3 · DAST, SBOM, pipeline complet et audit de sécurité

### TP5 · DAST avec OWASP ZAP

Un scan DAST de type baseline a été exécuté contre l'application de test avec OWASP ZAP. Le rapport initial/final conservé pour ce travail indique :

| Catégorie ZAP | Résultat |
|---|---:|
| `FAIL-NEW` | 0 |
| `WARN-NEW` | 4 |
| `PASS` | 64 |

Les quatre alertes de niveau Warning ne correspondent pas à des échecs bloquants `FAIL-NEW`. Les en-têtes de sécurité de l'application ont été renforcés à l'aide d'un hook Flask `@app.after_request`. Des tests vérifient la présence de ces en-têtes. Après les corrections, le job DAST a réussi. Les tests locaux ont donné **9 tests passés**.

Capture :

![DAST réussi après correction](screenshots/dast%20success.png)

### TP6 · Génération et analyse du SBOM

Un SBOM a été généré avec Syft au format CycloneDX JSON (`sbom.cdx.json`). L'artefact généré présente les caractéristiques suivantes :

| Indicateur | Résultat |
|---|---:|
| Taille du fichier SBOM | 988 450 octets |
| Nombre total de composants | 2 803 |
| Paquets Python identifiés | 15 |
| Dépendances transitives relevées hors de `requirements.txt` | 9 |

Les neuf dépendances transitives identifiées sont : `certifi`, `charset-normalizer`, `click`, `idna`, `itsdangerous`, `jinja2`, `markupsafe`, `packaging` et `pip`. Ce résultat montre que l'inventaire SBOM inclut des composants apportés indirectement par les dépendances déclarées, et pas uniquement les paquets listés directement dans `requirements.txt`.

Captures :

![Dépendances transitives identifiées](screenshots/Transitive%20dependencies%20.png)

![Artefact SBOM généré](screenshots/successful%20artifact.png)

### TP6 · Scan du SBOM avec Grype

Le SBOM a ensuite été analysé avec Grype. Le job a échoué avec le seuil `--fail-on high`, car des vulnérabilités HIGH affectant des paquets du système Debian de l'image ont été remontées. Les paquets cités dans les résultats incluent notamment `gcc-14-base`, `libgcc-s1`, `libstdc++6`, des composants ncurses, `perl-base`, `sqlite` et `bsdutils`.

**Interprétation :** l'échec Grype est un résultat réel du contrôle de vulnérabilités du SBOM. Il ne contredit pas automatiquement les résultats Trivy précédents : les outils, bases de vulnérabilités, périmètres et méthodes de détection peuvent différer. Il faut donc conserver les deux résultats et ne pas présenter Grype comme réussi.

Captures :

![Échec du scan Grype](screenshots/Failed%20Grype.png)

![Échec SBOM et jobs DAST et Publish ignorés](screenshots/SBOM%20fail,%20DAST,%20Publish%20skipped.png)

### TP6 · Organisation du pipeline complet

Le workflow complet a été organisé en vagues de jobs avec des dépendances explicites :

1. **Vague 1 — contrôles en parallèle :** `build-test`, `sast`, `secrets`, `sca` et `iac`.
2. **Vague 2 — contrôles dépendants :** `image-scan` et `sbom`, exécutés après les prérequis de la première vague.
3. **Vague 3 — DAST :** dépend de `image-scan` et `sbom`.
4. **Publication :** job `publish` dépendant de `dast`, exécuté uniquement lors d'un push sur `main`, avec les permissions nécessaires à la publication du package (`packages: write`).

Les actions GitHub utilisées sont épinglées sur des SHA complets. La publication sur GHCR intervient après les contrôles de sécurité prévus. Lorsque des jobs requis échouent, les jobs dépendants sont automatiquement ignorés (*skipped*) : cela explique notamment pourquoi le DAST et la publication apparaissent comme skipped dans l'exécution où le contrôle Grype/SBOM a échoué. Un job skipped n'est pas un contrôle qui a réussi.

Capture :

![Dépendances du pipeline et jobs ignorés après échec](screenshots/SBOM%20fail,%20DAST,%20Publish%20skipped.png)

### TP7 · Branche piège : injection de failles et vérification des contrôles

Une branche dédiée `piege` a été créée à partir de `feat/checkov-iac` pour injecter volontairement des défauts de sécurité. Le commit d'injection est `d80a258` (`test: inject intentional security flaws for TP7`). La branche a été poussée sur `origin piege` et une PR n°15 a été créée pour observer les contrôles. **Cette branche est volontairement vulnérable et ne doit pas être fusionnée dans `main` ni dans la branche de correction.**

| Faille injectée | Contrôle concerné | Résultat observé |
|---|---|---|
| Injection SQL dans `app/routes.py` | Semgrep / job `sast` | Le job `sast` a échoué sur la branche piège. |
| Fausse clé API codée en dur dans `app/partner.py` | Gitleaks / job `secrets` | Détection confirmée : `generic-api-key`, 1 secret détecté, job en échec. La valeur est masquée (`REDACTED`) dans le rapport. |
| `pyyaml==5.3.1` dans `requirements.txt` | Trivy SCA / job `sca` | Détection confirmée de `CVE-2020-14343`, sévérité CRITICAL, version corrective 5.4 ; job en échec. |
| Règle SSH Terraform ouverte à `0.0.0.0/0` dans `infra/debug.tf` | Checkov / job `iac` | Le contrôle attendu est `CKV_AWS_24`. Ne pas affirmer son résultat individuel sans la ligne de log correspondante ; l'exécution IaC a toutefois échoué sur les contrôles Kubernetes détaillés ci-dessous. |
| Pod Kubernetes privilégié dans `k8s/debug-pod.yaml` | Checkov / job `iac` | Détection confirmée : `CKV_K8S_16` en échec pour `Pod.nexanotes.debug`, ligne 12 (`privileged: true`). Plusieurs autres contrôles de durcissement du Pod debug ont également échoué. |
| Instruction `USER` supprimée du Dockerfile | Scan d'image / job `image-scan` | **Non vérifié dans cette exécution** : le job `image-scan` a été skipped en raison de l'échec de jobs requis en amont. Il ne faut donc pas prétendre que le scan d'image a détecté cette faille dans cette exécution. |

Le log Checkov du Pod debug signalait également plusieurs non-conformités de sécurité, notamment l'absence de probes, de restrictions de capabilities, de profil seccomp, de limites CPU/mémoire et de contexte de sécurité renforcé, ainsi que l'activation du token du ServiceAccount, l'utilisation d'un UID trop faible, l'absence de système de fichiers racine en lecture seule et l'autorisation de l'escalade de privilèges.

Le job image-scan ayant été skipped, la suppression de `USER` dans le Dockerfile constitue une faille injectée mais non validée par ce scan dans cette exécution. Cette distinction est importante pour l'audit.

Captures :

![Jobs en échec sur la branche piège](screenshots/Piege,%20failed%20jobs%20.png)

![Exécution du 7 décembre](screenshots/Capture%20d%27%C3%A9cran%202026-12-07%20161752.png).

### Bonus · Mini-audit du workflow historique

Le workflow historique `audit/legacy.yml` a été examiné. Il présentait plusieurs mauvaises pratiques de sécurité :

| N° | Non-conformité relevée | Correction proposée |
|---:|---|---|
| 1 | `permissions: write-all` accorde des droits excessifs. | Définir des permissions minimales au niveau global (`contents: read`) et n'ajouter les droits nécessaires qu'au job concerné. |
| 2 | Actions tierces référencées par `@master`, donc non figées. | Épingler chaque action sur un SHA complet vérifié. |
| 3 | Le secret est affiché avec `echo "token=${{ secrets.REGISTRY_TOKEN }}"`. | Ne jamais afficher un secret dans les logs ; le transmettre uniquement via un mécanisme sécurisé. |
| 4 | `pull_request_target` est combiné au checkout du code de la PR. | Utiliser `pull_request` pour les contrôles du code non fiable et ne pas exécuter le code d'une PR dans un contexte privilégié. |
| 5 | Le checkout ne garantit pas la récupération de tout l'historique pour Gitleaks. | Utiliser `fetch-depth: 0` pour permettre le scan de l'historique complet. |
| 6 | Semgrep utilise `continue-on-error: true`, ce qui neutralise son effet bloquant. | Supprimer `continue-on-error` et faire échouer le job sur les findings bloquants (`--severity ERROR --error`). |
| 7 | Aucun scan SCA et aucun scan de l'image ne sont prévus. | Ajouter Trivy pour les dépendances et l'image, avec un code de sortie bloquant. |
| 8 | Aucun contrôle de l'Infrastructure as Code n'est prévu. | Ajouter Checkov sur Terraform et Kubernetes. |
| 9 | Aucun contrôle DAST de l'application déployée n'est prévu. | Ajouter un environnement de test et un scan OWASP ZAP. |
| 10 | La tolérance aux erreurs permet au pipeline de continuer malgré les contrôles en échec. | Supprimer les contournements et faire dépendre la publication de la réussite des contrôles requis. |

Les trois risques les plus graves sont : l'utilisation de `pull_request_target` avec checkout du code de la PR, l'exposition du secret dans les logs et l'attribution de `write-all`. Les corrections prioritaires consistent à sécuriser le déclencheur et les permissions, supprimer toute exposition de secret, puis rendre les contrôles de sécurité réellement bloquants.

La priorité retenue pour le contrôle des secrets est un scan Gitleaks bloquant sur l'historique complet : supprimer un secret du dernier état du code ne suffit pas à le retirer de l'historique Git.

Un workflow corrigé a été préparé dans `audit/legacy_corrige.yml`. Sa syntaxe YAML a été vérifiée localement avec PyYAML : **`YAML syntax OK`**. La version corrigée prévoit des permissions réduites, des actions épinglées, des contrôles de sécurité bloquants et une publication séparée après les contrôles requis.

### Bilan du Jour 3

| Élément | Résultat |
|---|---|
| DAST OWASP ZAP | 0 `FAIL-NEW`, 4 `WARN-NEW`, 64 `PASS` ; job réussi après correction des en-têtes |
| Tests après corrections DAST | 9 tests passés |
| SBOM Syft | CycloneDX JSON, 2 803 composants, 15 paquets Python |
| Dépendances transitives | 9 identifiées hors de `requirements.txt` |
| Grype | Échec au seuil HIGH sur des vulnérabilités de paquets OS Debian ; résultat conservé comme échec |
| Pipeline complet | Jobs organisés en vagues avec dépendances ; DAST et publication skipped lorsque les prérequis échouent |
| Branche piège | Détections confirmées par Semgrep, Gitleaks, Trivy SCA et Checkov sur le Pod privilégié |
| Faille Dockerfile `USER` | Injectée mais scan image skipped dans cette exécution ; détection non confirmée |
| Mini-audit | 10 non-conformités relevées et corrections proposées |
| Workflow corrigé | `audit/legacy_corrige.yml`, syntaxe YAML validée |

---

## Annexe · Index des captures

Les captures suivantes sont présentes dans le dossier `screenshots/` montré dans l'explorateur du dépôt :

1. `01-protection-branche-main.png` — protection de `main`.
2. `02-push-direct-refuse.png` — push direct refusé (GH013).
3. `03-gitleaks-echec-initial.png` — échec initial Gitleaks.
4. `04-semgrep-echec-initial.png` — échec initial Semgrep.
5. `05-pr-premiere-execution-echec.png` — première exécution de la PR en échec.
6. `06-historique-executions-final-vert.png` — historique des exécutions finales vertes.
7. `Capture d'écran 2026-12-07 161752.png` — capture complémentaire de l'exécution du 7 décembre.
8. `dast success.png` — résultat DAST après correction.
9. `Failed Grype.png` — échec du scan Grype sur le SBOM.
10. `iac fail.png` — échec initial Checkov dans Actions.
11. `iac success.png` — job IaC réussi.
12. `Image scan fail PR.png` — échec initial du scan de l'image.
13. `image scan success.png` — scan de l'image réussi.
14. `kubernetes scan result.png` — résultats Checkov Kubernetes.
15. `Piege, failed jobs .png` — jobs en échec sur la branche piège.
16. `SBOM fail, DAST, Publish skipped.png` — échec SBOM/Grype et jobs dépendants skipped.
17. `SCA fail .png` — échec initial SCA.
18. `SCA success.png` — SCA après correction.
19. `successful artifact.png` — artefact SBOM généré.
20. `terraform scan result 2.png` — résultats Terraform après correction.
21. `terraform scan results.png` — résultats Terraform initiaux.
22. `Transitive dependencies .png` — dépendances transitives du SBOM.

---
