# FastHTML

FastHTML est un framework Python pour construire des applications web
serveur simples, interactives et rapides a prototyper. Il combine des routes
Python, des composants HTML en Python et l'interactivite HTMX.

Dans ce projet, FastHTML peut servir a transformer les rapports Obsidian en
interfaces consultables dans le navigateur: tableau de bord, liste de medias
orphelins, details d'une note, filtres, actions de diagnostic.

Documentation officielle utile:

- [FastHTML](https://www.fastht.ml/docs/index.html)
- [Guide concis](https://www.fastht.ml/docs/ref/concise_guide.html)
- [Composants FT](https://www.fastht.ml/docs/explains/explaining_xt_components.html)
- [HTMX](https://htmx.org/docs/)

## Pourquoi l'utiliser

### 1. Tout reste en Python

FastHTML permet d'ecrire les routes, les composants et la logique de rendu dans
le meme langage que les outils existants du projet.

```python
from fasthtml.common import *

app, rt = fast_app()


@rt("/")
def get():
    return Titled(
        "Obsidian Tools",
        Main(
            H1("Diagnostic du vault"),
            P("Rapports medias, notes bloquees et exports."),
        ),
    )


serve()
```

Avantage: pas besoin de creer une application front-end separee pour un outil
interne ou local.

### 2. Les composants sont de simples fonctions

Les composants FastHTML, aussi appeles composants FT, sont des fonctions Python
qui retournent du HTML. On peut donc composer l'interface comme du code Python
normal.

```python
from fasthtml.common import *


def StatCard(title: str, value: str, tone: str = "neutral"):
    colors = {
        "neutral": "border-slate-200 bg-white",
        "ok": "border-emerald-200 bg-emerald-50",
        "warn": "border-amber-200 bg-amber-50",
        "error": "border-rose-200 bg-rose-50",
    }
    return Article(
        H3(title),
        P(value, cls="text-2xl font-semibold"),
        cls=f"rounded border p-4 {colors[tone]}",
    )


def Dashboard():
    return Main(
        H1("Etat du vault"),
        Section(
            StatCard("Notes", "1 248", "ok"),
            StatCard("Medias orphelins", "32", "warn"),
            StatCard("References manquantes", "7", "error"),
            cls="grid gap-4 md:grid-cols-3",
        ),
    )
```

Avantage: les morceaux d'interface restent reutilisables et testables comme des
fonctions ordinaires.

### 3. L'interactivite simple ne demande pas de JavaScript dedie

FastHTML expose naturellement les attributs HTMX avec des noms Python:
`hx_get`, `hx_post`, `hx_target`, `hx_swap`, etc.

```python
from fasthtml.common import *

app, rt = fast_app()


@rt("/")
def get():
    return Titled(
        "Recherche medias",
        Main(
            H1("Medias orphelins"),
            Button(
                "Charger la liste",
                hx_get="/orphans",
                hx_target="#results",
                hx_swap="innerHTML",
            ),
            Div(id="results"),
        ),
    )


@rt("/orphans")
def get():
    medias = ["Images/logo ancien.png", "Docs/schema brouillon.pdf"]
    return Ul(*[Li(media) for media in medias])


serve()
```

Avantage: l'utilisateur clique, seule la zone cible est remplacee, et le serveur
renvoie simplement un fragment HTML.

### 4. Les formulaires restent directs

Un formulaire peut appeler une route Python et remplacer une zone de resultat
sans recharger toute la page.

```python
from fasthtml.common import *

app, rt = fast_app()


@rt("/")
def get():
    return Titled(
        "Filtrer les references",
        Main(
            H1("References manquantes"),
            Form(
                Input(name="query", placeholder="Nom de note ou media"),
                Button("Filtrer"),
                hx_get="/missing",
                hx_target="#results",
            ),
            Div(id="results"),
        ),
    )


@rt("/missing")
def get(query: str = ""):
    rows = [
        ("Guide export.md", "photo absente.jpg"),
        ("Inventaire.md", "scan introuvable.png"),
    ]
    filtered = [row for row in rows if query.lower() in " ".join(row).lower()]
    return Table(
        Thead(Tr(Th("Note"), Th("Reference"))),
        Tbody(*[Tr(Td(note), Td(ref)) for note, ref in filtered]),
    )


serve()
```

Avantage: les filtres et recherches locales peuvent etre ajoutes sans installer
un gros framework front-end.

### 5. Bon candidat pour visualiser les rapports generes

Les commandes actuelles produisent deja des donnees Markdown ou JSON. FastHTML
peut lire ces sorties et les presenter dans une interface plus confortable.

```python
import json
from pathlib import Path

from fasthtml.common import *

app, rt = fast_app()


def StatCard(title: str, value: str, tone: str = "neutral"):
    colors = {
        "neutral": "border-slate-200 bg-white",
        "warn": "border-amber-200 bg-amber-50",
        "error": "border-rose-200 bg-rose-50",
    }
    return Article(
        H3(title),
        P(value, cls="text-2xl font-semibold"),
        cls=f"rounded border p-4 {colors[tone]}",
    )


def load_diagnosis(path: Path) -> dict:
    if not path.exists():
        return {"missing": [], "orphans": []}
    return json.loads(path.read_text(encoding="utf-8"))


@rt("/")
def get():
    diagnosis = load_diagnosis(Path("diagnostics/obsidian_media_diagnosis.json"))
    missing = diagnosis.get("missing", [])
    orphans = diagnosis.get("orphans", [])

    return Titled(
        "Diagnostic Obsidian",
        Main(
            H1("Diagnostic Obsidian"),
            Section(
                StatCard("References manquantes", str(len(missing)), "error"),
                StatCard("Medias orphelins", str(len(orphans)), "warn"),
                cls="grid gap-4 md:grid-cols-2",
            ),
            H2("A verifier"),
            Ul(*[Li(item) for item in missing[:20]]),
        ),
    )


serve()
```

Avantage: la CLI reste la source fiable, et FastHTML ajoute seulement une couche
de lecture visuelle.

## Installation locale

FastHTML est optionnel pour `Obsidian_tools`. Pour l'essayer dans ce workspace:

```bash
uv add python-fasthtml
uv run python chemin/vers/app_fasthtml.py
```

L'application demarre ensuite en local, generalement sur une URL affichee dans
le terminal.

## Quand l'eviter

FastHTML est interessant pour un outil local, une interface interne ou un
prototype riche. Il est moins adapte si le besoin principal est une application
front-end tres complexe, hors ligne, avec beaucoup d'etat cote navigateur.

Pour ce projet, le bon usage serait progressif: garder les commandes CLI comme
base stable, puis ajouter une petite interface FastHTML pour explorer les memes
resultats plus confortablement.
