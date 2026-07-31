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
