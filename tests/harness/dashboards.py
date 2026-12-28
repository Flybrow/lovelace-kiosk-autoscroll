"""Vues et cartes dont les tests composent leurs tableaux de bord."""


def kiosk(**options):
    return {"type": "custom:kiosk-autoscroll-card", **options}


def tile(entity):
    return {"type": "tile", "entity": entity}


def text(title, lines=6, **options):
    """Carte texte ; avec `delay=2`, elle reste vide pendant 2 s."""
    content = "\n\n".join(f"line {n}" for n in range(lines))
    return {"type": "markdown", "content": f"### {title}\n{content}", **options}


def tall(path, *cards, count=12, **options):
    """Vue plus haute que l'ecran ; `cards` passe avant le contenu."""
    content = [text(f"{path} {n}") for n in range(count)]
    return {"title": path, "path": path, "cards": [*cards, *content], **options}


def short(path, *cards, **options):
    """Vue qui tient a l'ecran."""
    return tall(path, *cards, count=2, **options)


def sections(path, *cards):
    """Vue « sections » a une seule section."""
    return {"title": path, "path": path, "type": "sections", "max_columns": 1,
            "sections": [{"type": "grid", "cards": list(cards)}]}
