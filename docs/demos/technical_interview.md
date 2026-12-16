# Préparation à l’entretien technique — Agent Capability Graph

État vérifié le 10 décembre 2026. Ce document prépare la présentation du projet
à un chercheur ou ingénieur expérimenté en graphes de connaissances. Distinguer,
tout au long de la discussion, le comportement implémenté, les résultats observés
et les travaux prévus. Les chiffres ci-dessous décrivent cet instantané.

## 1. Présentation introductive

> Je développe un graphe de connaissances fondé sur des sources pour découvrir
> des outils MCP et des Agent Skills. La difficulté consiste à intégrer des
> métadonnées hétérogènes sans confondre une description, une exigence déclarée
> et une capacité inférée. Je consolide les sources dans une base SQLite
> canonique, puis je produis un graphe RDF avec des assertions de capacités et
> leur provenance. Je valide les contraintes applicatives avec SHACL et je réponds
> à des questions de compétence avec SPARQL. Le prototype fonctionne ; la qualité
> sémantique des annotations et l’efficacité de la recherche restent à évaluer.

Ne pas commencer par le nombre de triplets. Présenter d’abord le problème,
le modèle de preuve et une question à laquelle le graphe répond.

## 2. Déroulé de présentation proposé

| Durée | Sujet | Éléments à montrer |
| --- | --- | --- |
| 0–2 min | Problème et périmètre | Découverte d’outils et de Skills, déclaration et inférence |
| 2–5 min | Sources et identité | Base unique, identités canoniques, instantanés distincts des sources |
| 5–9 min | Modèle RDF | Ressource → assertion → capacité, preuves associées |
| 9–12 min | Extraction | Motifs historiques, catégories SKOS fixes et expérimentation LLM réelle |
| 12–15 min | Validation et SPARQL | Un résultat positif, sa preuve, une requête vide et son explication |
| 15–18 min | Résultats et évaluation | Mesures disponibles, revue sémantique, méthodes de référence prévues |
| 18–20 min | Limites et prochaines étapes | URI de publication, extension du corpus, évaluation et mise en production |

## 3. État exact de l’instantané

| Mesure | Valeur |
| --- | ---: |
| Base canonique | 510 serveurs, 55 outils, 275 Skills |
| Graphe RDF de requêtage | 10 serveurs, 55 outils, 269 Skills |
| Skills exclus du RDF | 6 |
| Triplets RDF | 43 326 |
| Concepts de capacités | 173 : 154 concepts de tâches historiques + 19 concepts fixes sélectionnés |
| Vocabulaire SKOS fixe | 20 concepts provisoires |
| Assertions de capacités | 719 |
| Assertions issues du LLM | 32, dont 6 issues du premier pilote |
| Assertions revues humainement | 0 |
| Questions de compétence / exécutions | 27 questions atomiques / 32 exemples |
| Exécutions avec résultats / vides / en erreur | 25 / 7 / 0 |
| SHACL : structure / couverture des ressources retenues | PASS / PASS |

Les chiffres sont associés à l’empreinte du graphe dans `reports/corpus/summary.json`.
Les 20 concepts fixes disponibles ne signifient pas que le graphe entier ne
contient que 20 capacités. Les 269 Skills n’ont pas tous été classés par un LLM.

Résultats historiques : 52 tests et 8 vérifications des contrats de requêtes ont
réussi le 8 décembre, avant les dernières modifications de persistance des
résultats LLM. La suite complète n’a pas été relancée pour ces modifications.
Une mesure locale antérieure donnait 35,66 secondes pour l’enchaînement de la
construction, de l’inventaire, de SHACL strict et des questions de compétence.
Il s’agit d’un échantillon local avec données en cache, pas d’une mesure du débit
du graphe actuel.

## 4. Architecture et choix d’implémentation

```mermaid
flowchart TD
  Inputs[Instantanés sélectionnés, registres, corps des Skills, version GitSkills] --> Import[Normalisation et rapprochement des identités]
  Import --> DB[(SQLite canonique)]
  DB --> Build[Construction RDF]
  DB --> Rules[Motifs de tâches détaillées et règles de catégories fixes]
  DB --> Prepare[Tâches LLM versionnées]
  Vocab[Vocabulaire SKOS fixe provisoire] --> Prepare
  Prepare --> Model[Appels explicites au modèle EURECOM]
  Model --> Check[Vérification des identifiants, citations exactes et sources]
  Check --> Results[Résultats fusionnés persistants et historique immuable]
  Rules --> Build
  Results --> Build
  Build --> Filter[Filtrage des Skills sans assertion]
  Filter --> Graph[Graphe RDF de requêtage]
  Graph --> SHACL[Contrôles de structure et de couverture]
  Graph --> SPARQL[Questions de compétence et requêtes de preuves]
  Graph --> Viewer[Explorateur local ciblé du graphe]
```

### Pourquoi faire coexister SQLite et RDF ?

SQLite est la base opérationnelle canonique : identités des entités,
enregistrements sources, observations, documents et correspondances vérifiées
avec la version du corpus. Les transactions et clés étrangères permettent de
contrôler les imports. RDF est la projection sémantique utilisée pour les
relations explicites, les identifiants interopérables et les requêtes de graphe.
Le constructeur ne fusionne pas indépendamment plusieurs bases à chaque exécution.

Compromis : les deux représentations doivent rester synchronisées. `import`
modifie SQLite ; `run` reconstruit le RDF et effectue la validation ;
`competency-questions` actualise les rapports d’exécution. Les artefacts générés
ne sont pas la source de vérité principale.

### Pourquoi RDF plutôt que seulement SQL ?

RDF exprime des relations typées entre serveurs, outils, Skills, concepts et
preuves, avec des termes de vocabulaire réutilisables. SPARQL permet des jointures
et des parcours sur ce modèle. SQL pourrait implémenter une grande partie du
prototype ; le choix repose sur l’interopérabilité du modèle et la sémantique
explicite, pas sur l’idée que les requêtes de graphe seraient toujours plus rapides.

### Pourquoi RDFLib plutôt qu’un triplestore ?

Le graphe actuel tient dans un traitement Python local et convient à une
démonstration. RDFLib réduit l’infrastructure nécessaire et facilite la
reconstruction et l’inspection des fichiers. Il n’existe actuellement ni service
SPARQL public, ni stockage distribué, ni mesure démontrant les performances sur
des millions de ressources. Le choix futur d’un triplestore doit dépendre des
mesures de charge, des besoins d’accès et du cycle de vie du graphe, plutôt que
d’un seuil arbitraire de triplets.

Parcours du code : `pipeline.py` → `cli.py` → `database.py` / `build.py` →
`capabilities.py` / `query.py` / `validation.py`.

## 5. Modèle conceptuel et réutilisation des vocabulaires

| Entité | Signification |
| --- | --- |
| `MCPServer` | Description du logiciel serveur, pas d’une session cliente active |
| `MCPTool` | Opération déclarée rattachée à un serveur parent canonique |
| `AgentSkill` | Ensemble d’instructions pouvant inclure scripts, références et fichiers associés |
| `Capability` | Concept normalisé de tâche ou de catégorie, pas une fonction exécutable |
| `CapabilityAssertion` | Association entre ressource et capacité avec méthode, preuve et statut |
| `SourceDocument` | Document source utilisé pour justifier l’information enregistrée |

Le nom d’un Skill, le nom d’un outil et le libellé d’une capacité sont différents.
Une étiquette comme `OpenTelemetry` est une métadonnée thématique fournie par la
source ; elle ne prouve pas que la ressource réalise du traçage.

Réutilisation : `schema:name`, `schema:description`, `schema:license`, concepts,
libellés et schémas SKOS, relations de dérivation PROV et termes RDF/RDFS/OWL.
Les termes locaux décrivent les relations et preuves propres au domaine.
L’ontologie utilise le vocabulaire OWL, mais aucun raisonnement OWL n’est activé
dans le pipeline.

## 6. Pourquoi utiliser un nœud d’assertion ?

La relation de capacité implémentée est une association n-aire :

```turtle
@prefix acg: <urn:acg:ontology:> .
@prefix ex: <https://example.org/interview/> .

# Identifiants illustratifs : explication du modèle, pas extrait du graphe réel.
ex:tool a acg:MCPTool ; acg:hasCapabilityAssertion ex:claim .
ex:claim a acg:CapabilityAssertion ;
    acg:assertedCapability ex:webSearch ;
    acg:basedOnSource ex:sourceSnapshot ;
    acg:assertionMethod acg:inferred ;
    acg:evidenceText "Search the Web" ;
    acg:reviewStatus "candidate_for_human_review" .
```

Une ressource peut être associée à plusieurs concepts ; une même association
peut avoir plusieurs assertions appuyées sur des sources différentes. Ce modèle
permet d’attacher citations, méthode d’extraction, statut, empreinte du contenu
source et positions textuelles, sans donner la même confiance à toutes les annotations.

Ce modèle n’est pas automatiquement équivalent à la réification RDF. Les
assertions de capacités sont des entités applicatives. Pour les propriétés
standards directes, la provenance utilise `rdf:Statement`, `rdf:subject`,
`rdf:predicate`, `rdf:object` et des liens vers les sources. Un énoncé réifié seul
n’affirme pas le triplet correspondant ; le constructeur matérialise aussi ce triplet.

D’autres choix seraient des graphes nommés par source ou activité, ou des
annotations d’énoncés de type RDF-star. Le prototype utilise un graphe RDF
ordinaire et des nœuds explicites pour rester compatible avec RDFLib et SHACL.
Il n’implémente pas la gestion du cycle de vie de graphes nommés ni un modèle
PROV complet d’activités et d’agents.

## 7. Résolution des identités et versionnement des sources

- Les Skills sont rapprochés par dépôt et chemin de `SKILL.md`, pas par nom affiché.
- Les serveurs sont rapprochés par preuves de dépôt ou de paquet, ou par alias
  explicitement revus. Un monorepo partagé ne suffit pas.
- Les outils sont rapprochés par serveur parent canonique et nom exact. Deux
  outils de même nom exposés par des serveurs différents restent distincts.
- Les enregistrements des différentes sources restent liés à l’identité canonique ;
  ils ne sont pas supprimés après rapprochement.

Il s’agit d’un rapprochement déterministe prudent, pas d’une résolution
probabiliste des entités. Les paquets renommés ou déplacés peuvent rester non
résolus. L’égalité des noms n’est pas un remplacement fiable. Une empreinte
identifie un contenu, pas une identité sémantique ni sa validité.

Pour la version GitSkills, les jointures utilisent les empreintes des fichiers
et les noms des dépôts. Les correspondances avec les Skills locaux vérifient
le dépôt, le chemin et la compatibilité des empreintes de contenu. Dépôt et chemin
ne suffisent pas à importer les champs d’une autre révision. Empreintes de blobs
Git, révisions de dépôt et empreintes SHA-256 ont des significations différentes.

Les identifiants actuels sont des URN provisoires. Une publication HTTPS avec
w3id est documentée, mais ni déployée ni enregistrée. Les règles de
canonicalisation ne constituent pas encore un registre d’identifiants persistants
couvrant tous les changements de sources. Lors de la publication, il faudra
distinguer l’identité stable de la ressource des instantanés versionnés de ses
sources. Ne pas annoncer aujourd’hui une publication Linked Data déréférençable
avec identifiants stables.

## 8. Propriétés standards et métadonnées personnalisées

La découverte utilise des valeurs directes :

```turtle
@prefix acg: <urn:acg:ontology:> .
@prefix schema: <https://schema.org/> .
@prefix ex: <https://example.org/interview/> .
ex:skill schema:license "MIT" ;
         acg:compatibility "Python 3.10+" ;
         acg:allowedTool "Read" .
```

Ces déclarations sont illustratives et ne concernent pas un Skill réel précis.
Les propriétés directes simplifient les requêtes. Des énoncés de provenance
facultatifs indiquent l’origine des valeurs. Les déclarations `metadata.*`
conservent leur périmètre et leurs valeurs brutes ; elles ne deviennent pas
silencieusement des déclarations standards faisant autorité.

Limites d’interprétation :

- La licence d’un dépôt n’est pas héritée automatiquement par un Skill.
- Une chaîne de licence peut nommer une licence ou renvoyer à un fichier ; la
  normalisation SPDX et la vérification juridique ne sont pas terminées.
- `allowedTool` est une déclaration, pas un mécanisme d’autorisation ni un lien
  vérifié vers une instance d’outil MCP.
- La compatibilité est déclarée, pas garantie par un test d’environnement.
- Un booléen absent est inconnu, pas automatiquement faux.

La revue de préparation à l’entretien a identifié 20 nœuds génériques résiduels
`MetadataObservation` issus de l’ancien mapping. Le nettoyage du 10 décembre a
étendu la migration et l’audit aux observations génériques et spécifiques aux
Skills. Le graphe reconstruit ne contient plus d’observations génériques de
premier niveau pour ces champs standards et contient 595 énoncés de propriétés
liés à leurs sources, chacun accompagné de son triplet direct. Les déclarations
brutes restent dans SQLite ; les métadonnées personnalisées imbriquées conservent
leur propre périmètre.

## 9. Extraction des capacités et vocabulaire SKOS fixe

### Trois artefacts différents

1. `capability_vocabulary.json` : motifs pour extraire des tâches détaillées.
2. `capabilities_v1.ttl` : 20 concepts SKOS larges et sélectionnables.
3. `skill_capability_rules.json` : motifs lexicaux proposant ces catégories à
   partir des descriptions ; ce ne sont ni des règles apprises ni des
   classifieurs sémantiques validés.

Le vocabulaire fixe est une proposition de modélisation assistée par IA, élaborée
à la suite de la demande de limiter la multiplication des libellés. Il ne vient
pas de GitSkills et ne résulte pas d’une expérience validée de clustering statistique.

Les 20 concepts sont tous des concepts de premier niveau. Il n’existe pas encore
de liens `skos:broader` ou `skos:narrower`. SKOS permet de représenter des concepts
avec des libellés et des schémas ; écrire une liste en SKOS ne valide ni sa
couverture ni sa granularité. Voir la [référence SKOS du W3C](https://www.w3.org/TR/skos-reference/).

Les tâches historiques détaillées coexistent avec les catégories larges. Les
catégories LLM utilisent `capabilityAction = perform` et le libellé de catégorie
comme objet. Une requête fine sur `search` + `web` ne retrouve donc pas
automatiquement toutes les ressources classées dans `information-retrieval`.
C’est un problème réel d’alignement du modèle et des requêtes, pas une inférence
déjà résolue par SKOS.

### Composition des assertions

| Type de preuve | Assertions de capacités |
| --- | ---: |
| Règles lexicales de catégories fixes | 464 |
| Mappings directs de descriptions de Skills | 102 |
| Mappings de descriptions du corpus sélectionné | 47 |
| Assertions de serveurs dérivées des outils | 47 |
| Sélections LLM | 32 |
| Preuves statiques d’enregistrement | 17 |
| Correspondances de tâches dans les corps des Skills | 5 |
| Mappings de descriptions secondaires | 5 |

Total : 719. `curatorMapped` désigne une méthode de mapping, pas une approbation
`reviewed` ; toutes les assertions actuelles restent candidates.

## 10. Expérimentation LLM et contrôles de fiabilité

Les sources sont les corps complets en cache ou, à défaut, les descriptions,
découpés en segments de 8 000 caractères sans chevauchement. Chaque tâche contient
le vocabulaire fixe, l’identité et l’empreinte de la source, la position du segment
et un prompt versionné. Le modèle sélectionne jusqu’à cinq identifiants de
concepts autorisés et fournit des citations exactes, ou s’abstient ou propose
une catégorie.

La validation contrôle le schéma, les identifiants autorisés, les doublons,
l’identité de la source et les positions des citations. Python peut corriger une
position erronée uniquement si la citation exacte apparaît une seule fois dans
le texte. Il ne corrige pas les citations paraphrasées. Une sortie techniquement
valide peut rester sémantiquement incorrecte.

L’adaptateur EURECOM utilise un appel API explicite. Les réponses enregistrées
sont fusionnées par identifiant de tâche et sauvegardées progressivement ; les
succès compatibles sont réutilisés à la reprise. Un échec ne supprime pas les
succès précédents. Les réponses historiques utilisent leur prompt original
archivé, avec contrôle de compatibilité des sources et du vocabulaire. C’est une
réutilisation tenant compte de la provenance, pas une génération déterministe du modèle.

L’expérience complémentaire sur 23 Skills a produit 17 classifications candidates,
4 cas avec suggestions uniquement et 2 abstentions. Il y a 5 suggestions au total,
car un Skill classé a aussi proposé une catégorie de domaine manquante. Deux
sorties sur le corps complet de `wiki-architect` ont été rejetées pour citation
inexacte ; une requête distincte sur sa description a réussi. Aucune correction
silencieuse n’a été apportée à la sortie brute.

Six ressources restent exclues : `zero-wfc`, `csj-reproducibility`, `era-guide`,
`template-skill`, `specialist-jira-analyst` et `defi-amm-security`.
Les suggestions attendent une revue humaine ; aucune extension automatique du
vocabulaire n’a eu lieu.

## 11. Dérivation des capacités des serveurs

Le constructeur projette les assertions des outils sur leur serveur : si un
outil exposé possède une assertion pour le concept C, le serveur reçoit une
assertion dérivée pour C, liée aux assertions et sources justificatives des outils.

Cette dérivation est matérialisée en Python, pas par raisonnement OWL. Elle
signifie « disponible via au moins un outil exposé enregistré », pas « tous les
outils le font » ni « le serveur a été exécuté avec succès ». Le statut reste
candidat ; la validation vérifie que l’outil justificatif appartient au serveur
et utilise le même concept. Une future politique d’approbation devra propager
les statuts de revue ou de rejet des preuves, sans assimiler dérivation et approbation.

## 12. Sens et limites de la validation

Le pipeline transmet le graphe et les contraintes à pySHACL avec
`inference='none'` et `meta_shacl=True`. Meta-SHACL vérifie le graphe de contraintes.
L’appel actuel ne fournit pas l’ontologie comme graphe d’inférence ; il ne faut
pas présenter les déclarations de domaine et de portée RDFS/OWL comme si le
validateur matérialisait tous les types inférés.

| Niveau | Ce qu’il établit | Ce qui reste inconnu |
| --- | --- | --- |
| Analyse syntaxique et jointures | Syntaxe acceptée, identités et sources compatibles par empreinte | Sens et véracité des descriptions |
| Contrôles de preuves | Citations exactes et positions valides dans le texte enregistré | La citation justifie-t-elle réellement la catégorie ? |
| SHACL structurel | Respect des contraintes sur les types, liens et cardinalités | Exactitude de la classification |
| SHACL de couverture | Présence d’une assertion pour chaque ressource retenue ciblée | Rappel sur tous les candidats d’origine |
| Exécution des requêtes | SPARQL exécutable sur cet instantané | Exactitude et exhaustivité des réponses attendues |
| Évaluation humaine et par tâches | Encore à réaliser | Qualité sémantique et bénéfice pratique pour la découverte |

L’absence dans le graphe RDF ne signifie pas que l’information est fausse dans
le monde réel. L’application applique des contraintes explicites de présence et
un filtrage sur un instantané fini. Exécuter SHACL ne transforme pas globalement
RDF en système à monde fermé. SHACL valide un graphe par rapport à des conditions,
pas la vérité des faits : [standard SHACL du W3C](https://www.w3.org/TR/shacl/).

Les contraintes ne couvrent pas automatiquement tout : elles ne prouvent ni
l’exactitude lexicale des preuves, ni l’intégrité SKOS complète, ni la stabilité
des identifiants de publication, ni le comportement réel des outils.

## 13. Explication SPARQL et exemple de démonstration

CQ01 parcourt les nœuds d’assertion, limite l’action à `search` et vérifie que
l’objet enregistré contient `web`. L’appartenance au résultat ne dépend ni d’un
serveur associé ni d’une source liée. Les libellés sont facultatifs et DISTINCT
évite les doublons dus à plusieurs assertions justificatives.

```sparql
PREFIX acg: <urn:acg:ontology:>
PREFIX schema: <https://schema.org/>
SELECT DISTINCT ?tool ?toolName WHERE {
  ?tool a acg:MCPTool ;
        acg:hasCapabilityAssertion/acg:assertedCapability ?capability .
  ?capability acg:capabilityAction ?action ; acg:capabilityObject ?object .
  FILTER(LCASE(STR(?action)) = "search")
  FILTER(CONTAINS(LCASE(STR(?object)), "web"))
  OPTIONAL { ?tool schema:name ?toolName }
}
```

Réponse dans cet instantané : `brave_web_search`. La correspondance sur l’objet
est une traduction lexicale du besoin, pas une preuve de recherche sur tout le
Web. Une collection Web restreinte ou une sous-chaîne sans rapport peut produire
un faux positif. Un modèle contrôlé plus précis de l’objet améliorerait ce point.

CQ02 recherche des mentions de formats dans les descriptions. Ses lignes PDF ne
correspondent pas à cinq paquets dont la capacité PDF serait vérifiée. Conserver
cette distinction en démonstration. CQ11 sur les licences donne 239 résultats
sur les ressources typées ; un audit distinct compte 219 Skills licenciés
uniques. Résultats, ressources, observations et assertions sont des unités différentes.

Les sept exécutions vides concernent les schémas de sortie, les ressources, les
prompts, les exigences d’authentification, les signaux de risque, les ressources
retenues non classées et le paramètre disable-model-invocation. La requête sur
les ressources non classées est volontairement vide après filtrage. Les autres
cas reflètent des lacunes de données ou de mapping ; les prédicats existent déjà.
Des signaux d’authentification inconnus ne doivent pas devenir des exigences
connues des entités.

## 14. Questions difficiles et réponses défendables

**Quelle est ta contribution au-delà d’un convertisseur JSON vers RDF ?**
Le rapprochement des identités canoniques, la distinction entre déclarations
sources et capacités candidates, le suivi des preuves et versions, l’extraction
contrôlée, la modélisation guidée par les questions et un workflow vérifiable de
validation et de requêtage. Une amélioration par rapport à des méthodes plus
simples reste une hypothèse, pas un résultat mesuré.

**Pourquoi ne pas utiliser uniquement des embeddings ?**
Les embeddings peuvent retrouver des paraphrases manquées par les règles
lexicales. RDF apporte des relations explicites, des contraintes et une provenance
inspectables. Il faut comparer les approches sur les mêmes tâches de test ; une
approche hybride pourrait être meilleure.

**Que signifie réellement une capacité ?**
Un concept de tâche ou de catégorie associé à une ressource selon une preuve
enregistrée et une méthode d’extraction donnée. Cette association exprime une
information conditionnelle issue des sources, pas une garantie d’exécution.

**Pourquoi SKOS plutôt que des classes OWL pour chaque capacité ?**
Le besoin actuel est une classification contrôlée avec libellés, définitions et
périmètre, sans affirmer de conditions opérationnelles nécessaires et suffisantes.
Un modèle OWL plus expressif doit être justifié par des besoins de raisonnement
formalisables et évaluables. SKOS ne remplace pas la revue sémantique.

**Pourquoi ne pas utiliser `owl:sameAs` pour les doublons ?**
Le rapprochement associe des enregistrements sources à des entités canoniques.
Des libellés égaux ou un dépôt partagé ne suffisent pas à affirmer une identité
sémantique universelle. La canonicalisation explicite est plus facile à auditer
avec les preuves d’identité disponibles.

**Peux-tu affirmer que la provenance est complète ?**
Le projet enregistre beaucoup d’éléments sur les sources et l’extraction, mais
pas une provenance universellement complète. L’auteur de certaines règles
historiques est partiellement inconnu ; les activités nommées, tous les effets
des collectes externes et les versions persistantes de publication ne sont pas
entièrement modélisés. Préciser les champs enregistrés pour chaque méthode.

**Pourquoi filtrer les Skills non classés ? Cela ne gonfle-t-il pas la qualité ?**
Le filtrage rend la vue de découverte exploitable, mais peut masquer des
ressources pertinentes. Tous les candidats restent dans SQLite et dans le rapport
d’exclusion. L’évaluation doit considérer les 275 Skills et compter les Skills
pertinents exclus comme des résultats manqués. Un PASS de couverture sur le
graphe retenu ne mesure pas le rappel global de l’extraction.

**Comment sais-tu que l’ontologie est suffisante ?**
Chaque question de compétence peut être formulée avec les prédicats existants.
Cela montre l’expressibilité des besoins retenus, pas l’exhaustivité du domaine,
la correction des requêtes ni la couverture suffisante des sources.

**Le graphe fait-il réellement du raisonnement ?**
L’exécution actuelle matérialise surtout des règles applicatives déterministes
et des candidats LLM ; le raisonnement OWL/RDFS est désactivé. Un chemin de
propriétés SPARQL est un parcours de requête, pas automatiquement un nouveau fait inféré.

**Les URI sont-elles stables et déréférençables ?**
Ce sont des URN locales provisoires. La publication HTTPS/w3id est conçue mais
reste à réaliser. La persistance des identités après réimport ou renommage doit
être renforcée.

**Les empreintes suffisent-elles à la reproductibilité ?**
Non. Elles identifient le contenu ; il faut aussi des instantanés accessibles,
des versions, une configuration et un environnement compatible. Les empreintes
de fichiers portent sur les octets ; l’équivalence de graphes RDF n’est pas
l’identité de leurs sérialisations Turtle. Une reconstruction stable observée
ne garantit pas une sérialisation canonique. La
[spécification des concepts RDF](https://www.w3.org/TR/rdf11-concepts/)
distingue les graphes de leurs sérialisations concrètes.

**Le système peut-il passer à l’échelle du corpus GitSkills complet ?**
La version du corpus contient des millions de contenus, mais seul un sous-ensemble
local vérifié est importé. Aucun chargement RDF complet ni benchmark de débit
soutenu n’a été réalisé. Les imports par flux ou lots et les projections sélectives
doivent être mesurés avant toute affirmation de passage à l’échelle.

**Quels sont tes résultats les plus solides ?**
Un pipeline local complet fonctionnel, des réponses reliées à leurs sources,
des contrôles SHACL réussis, un diagnostic des exclusions et une expérimentation
LLM avec vocabulaire contrôlé, conservation des succès et rejet de preuves
invalides. La précision de la recherche et son efficacité sur des tâches réelles
ne sont pas encore établies.

## 15. Plan d’évaluation à défendre

Maintenance : l’ontologie v0.2.0 supprime trois domaines trop restrictifs de
propriétés partagées et aligne le texte des URL de dépôt avec leur type déclaré.
SHACL vérifie les alternatives autorisées pour les types de sujets.
`pipeline.py ontology-check` complète SHACL avec un audit local du schéma,
des données et de SKOS ; ce n’est pas une preuve de cohérence OWL.
Voir le [guide de l’ontologie](../../ontology/README.md).

Distinguer trois évaluations :

1. **Extraction :** catégories multi-étiquettes revues indépendamment, preuves
   sources exactes, accord entre évaluateurs et arbitrage, précision/rappel/F1
   par concept et analyse des abstentions.
2. **Découverte :** mêmes identités candidates et mêmes informations disponibles
   pour le graphe et les références mots-clés/BM25, étiquettes sources et
   embeddings à version fixée ; tâches de développement et de test distinctes ;
   précision@k, rappel@k, MRR et nDCG lorsque les jugements le permettent.
3. **Exécution des tâches :** adapter des tâches SkillsBench/MCP-Atlas après
   rapprochement avec les identités locales. Fixer agent, modèle et budget, puis
   faire varier le moteur de recherche. Inclure des conditions sans recherche
   et avec sélection idéale des ressources par un oracle.

Un oracle SPARQL écrit manuellement n’est pas un système complet de découverte
en langage naturel. La traduction du besoin en concepts et requêtes doit aussi
être définie et mesurée. Un ensemble de résultats SPARQL non ordonnés nécessite
une politique de classement explicite pour une comparaison des k premiers résultats.

Implémentation du 10 décembre : un ensemble figé de 330 ressources et douze
tâches de développement disposent de classements BM25, par étiquettes déclarées
et par graphe adapté manuellement. Les six Skills exclus restent candidats.
Le graphe utilise actuellement des preuves plus riches ; la condition d’égalité
des informations reste un contrôle prévu. Les jugements humains de pertinence
sont en attente ; un exercice de recherche Web sur 55 outils et une tâche permet
une première revue réduite. Un seul candidat possède des étiquettes déclarées.

Les inventaires publics sont fixés à des révisions précises pour SkillsBench
(87 chemins de définition de tâches et 232 chemins de Skills inclus) et MCP-Atlas
(36 déclarations de serveurs). Ces nombres ne prouvent ni les correspondances
avec les identités locales ni l’exécution native des tâches. Embeddings,
jugements sur des tâches de test et exécutions natives avec oracle restent à faire.
Aucun score de précision ni d’exécution externe n’est disponible. Voir le
[workflow exécutable](../evaluation/discovery_workflow.md) et le
[plan d’adaptation](../evaluation/benchmark_adaptation.md).

## 16. Séquence de démonstration

Préparer le visualiseur avant l’entretien ; ne pas dépendre uniquement d’un
appel réseau en direct pour montrer les preuves. Sauf indication contraire,
les commandes utilisent le graphe déjà généré.

```bash
# 1. Nombre de ressources et couverture des annotations
.venv/bin/python pipeline.py database
.venv/bin/python pipeline.py inventory
# 2. Réponse minimale, puis explication avec preuve source
.venv/bin/python pipeline.py query cq01_web_search.rq
.venv/bin/python pipeline.py query cq06_assertion_evidence.rq --name brave_web_search
# 3. Métadonnées directes et requête distincte de preuves
.venv/bin/python pipeline.py query cq18_compatibility.rq
.venv/bin/python pipeline.py query skill_standard_properties_evidence.rq
# 4. Résultat vide valide et lacune documentée
.venv/bin/python pipeline.py query cq08_tool_outputs.rq
# 5. Preuve LLM candidate, sans approbation humaine affirmée
.venv/bin/python pipeline.py query llm_capability_evidence.rq --name refactoring-code
# 6. Conformité technique
.venv/bin/python pipeline.py validate --strict
```

Visualiseur :

```bash
.venv/bin/python pipeline.py visualize
.venv/bin/python -m http.server 8000 --bind 127.0.0.1 --directory reports/visualization
```

Ouvrir `http://127.0.0.1:8000/graph.html`. Commencer par Brave, puis examiner
`refactoring-code` et `pdf`. Le visualiseur présente une projection ciblée,
pas tous les triplets RDF. Arrêter le serveur avec Ctrl+C.

Si une requête de démonstration ne renvoie rien, expliquer la lacune enregistrée ;
ne pas affirmer que l’écosystème réel ne possède aucune fonctionnalité correspondante.

## 17. Formulations à éviter

| À éviter | À dire plutôt |
| --- | --- |
| « SHACL prouve que les capacités sont correctes » | « SHACL valide des contraintes structurelles et applicatives explicites » |
| « Tous les Skills ont été classés par le modèle » | « Les annotations combinent règles historiques, motifs lexicaux et résultats LLM » |
| « Le vocabulaire comporte 20 catégories hiérarchisées » | « Le vocabulaire fixe comporte 20 concepts de premier niveau, sans hiérarchie broader/narrower pour le moment » |
| « Curator mapped signifie revu » | « Méthode et statut de revue sont distincts ; les assertions actuelles sont candidates » |
| « Le graphe passe à l’échelle de millions de ressources » | « Le corpus amont contient des millions d’enregistrements ; le prototype projeté est beaucoup plus petit » |
| « Toutes les observations de métadonnées ont disparu » | « Les champs standards des Skills utilisent des propriétés directes ; les métadonnées personnalisées conservent des observations contextualisées » |
| « Nous faisons mieux que la recherche par mots-clés » | « Le protocole comparatif est préparé ; les résultats restent à établir » |
| « Les données sont sous licence parce que le dépôt indique MIT » | « Les déclarations de licence du Skill et du dépôt restent distinctes » |

## 18. Dernière vérification avant l’entretien

- Expliquer sans notes un parcours réel ressource → assertion → capacité → source.
- Distinguer schéma, instances, vocabulaire et contraintes SHACL.
- Expliquer séparément propriétés directes, assertions n-aires et provenance des énoncés.
- Montrer un risque de faux positif et une abstention justifiée, pas seulement des réussites.
- Prévoir une diapositive ou section sur l’implémentation et une autre sur l’évaluation prévue.
- Distinguer ton travail d’intégration de la collecte et de l’analyse amont de Lin.
- Expliquer l’origine assistée par IA des propositions de modélisation et leur validation à venir.
- Garder le résumé de l’instantané et le visualiseur enregistré accessibles en cas de panne réseau.

## 19. Index du code et des preuves

| Sujet | Fichier principal |
| --- | --- |
| Identités canoniques | `src/acg/database.py` |
| Orchestration RDF | `src/acg/build.py` |
| Provenance des propriétés standards | `src/acg/standard_properties.py` |
| Méthodes de capacités et dérivation | `src/acg/capabilities.py` |
| Extraction LLM versionnée et reprenable | `src/acg/llm_extraction.py` |
| Paramètres de validation | `src/acg/validation.py` |
| Contraintes principales | `ontology/shapes.ttl`, `ontology/coverage.ttl` |
| Concepts contrôlés | `ontology/capabilities_v1.ttl` |
| Sémantique des questions | `queries/competency_questions.md`, `queries/cq01_web_search.rq` |
| Chiffres de l’instantané | `reports/corpus/summary.json` |
| Expérimentation LLM complémentaire | `reports/llm/excluded_experiment.json` |
| Preuves des requêtes | `reports/queries/competency_coverage.csv` |
| Tests et durées historiques | `reports/validation/tests_summary.json`, `reports/benchmark/summary.json` |
