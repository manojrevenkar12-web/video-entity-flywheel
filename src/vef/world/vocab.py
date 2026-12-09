"""
The vocabulary the synthetic platform is written in: a small knowledge graph of real-world entities, chosen so that
many share a surface form ("Apple", "Python", "Queen", "Paris", "Saturn"), plus the cue words each entity type tends
to appear with, in English, French and German.

Maturity: 0 = fine for children, 1 = general audience, 2 = not for children (violence, horror, gambling, alcohol).
"""
from __future__ import annotations

from dataclasses import dataclass, field

LANGS = ("en", "fr", "de")
VERTICALS = ("music", "gaming", "tech", "cooking", "kids", "travel", "sports", "science", "film")


@dataclass(frozen=True)
class EntitySpec:
    key: str
    name: str
    type: str
    verticals: tuple[str, ...]
    maturity: int
    popularity: int
    aliases: dict[str, tuple[str, ...]] = field(default_factory=dict)  # per language; "*" applies to all


def E(key, name, type_, verticals, maturity, popularity, **aliases) -> EntitySpec:
    return EntitySpec(key, name, type_, tuple(verticals.split()), maturity, popularity,
                      {k.replace("all", "*"): tuple(v.split("|")) for k, v in aliases.items()})


ENTITIES: list[EntitySpec] = [
    # technology, and its namesakes
    E("apple_inc", "Apple Inc.", "Company", "tech", 1, 95, all="Apple|Apple Inc."),
    E("apple_fruit", "Apple (fruit)", "Food", "cooking kids", 0, 60, en="apple|apples", fr="pomme|pommes", de="Apfel|Äpfel"),
    E("python_lang", "Python (programming language)", "ProgrammingLanguage", "tech", 1, 80, all="Python"),
    E("python_snake", "Python (snake)", "Animal", "kids science", 0, 40, en="python", fr="python", de="Python"),
    E("java_lang", "Java (programming language)", "ProgrammingLanguage", "tech", 1, 60, all="Java"),
    E("java_island", "Java (island)", "Place", "travel", 1, 25, all="Java"),
    E("rust_lang", "Rust (programming language)", "ProgrammingLanguage", "tech", 1, 40, all="Rust"),
    E("rust_game", "Rust (video game)", "VideoGame", "gaming", 2, 50, all="Rust"),
    E("raspberry_pi", "Raspberry Pi", "Hardware", "tech", 0, 50, all="Raspberry Pi"),
    E("raspberry_fruit", "Raspberry", "Food", "cooking", 0, 30, en="raspberry|raspberries", fr="framboise|framboises", de="Himbeere|Himbeeren"),
    E("android_os", "Android (operating system)", "Software", "tech", 1, 85, all="Android"),
    E("linux", "Linux", "Software", "tech", 1, 60, all="Linux"),
    E("amazon_co", "Amazon (company)", "Company", "tech", 1, 90, all="Amazon"),
    E("amazon_river", "Amazon River", "Place", "travel science", 0, 40, en="Amazon|Amazon River", fr="Amazone", de="Amazonas"),
    E("saturn_planet", "Saturn (planet)", "Planet", "science kids", 0, 50, en="Saturn", fr="Saturne", de="Saturn"),
    E("saturn_retail", "Saturn (electronics retailer)", "Company", "tech", 1, 20, de="Saturn"),
    E("mars_planet", "Mars (planet)", "Planet", "science kids", 0, 60, all="Mars"),
    E("mars_inc", "Mars Inc.", "Company", "cooking", 1, 30, all="Mars"),
    E("mercury_planet", "Mercury (planet)", "Planet", "science", 0, 45, en="Mercury", fr="Mercure", de="Merkur"),
    # music
    E("freddie_mercury", "Freddie Mercury", "MusicArtist", "music", 1, 70, all="Mercury|Freddie Mercury"),
    E("queen_band", "Queen (band)", "MusicArtist", "music", 1, 80, all="Queen"),
    E("elizabeth_ii", "Elizabeth II", "Monarch", "science travel", 1, 70, en="the Queen|Queen Elizabeth", fr="la reine|reine Elizabeth", de="die Queen|Königin Elizabeth"),
    E("prince_artist", "Prince (musician)", "MusicArtist", "music", 1, 55, all="Prince"),
    E("prince_william", "Prince William", "Monarch", "science", 1, 50, all="Prince William|Prince"),
    E("prince_royce", "Prince Royce", "MusicArtist", "music", 1, 35, all="Prince Royce|Prince"),
    E("daft_punk", "Daft Punk", "MusicArtist", "music", 1, 60, all="Daft Punk"),
    E("stromae", "Stromae", "MusicArtist", "music", 1, 55, all="Stromae"),
    E("rammstein", "Rammstein", "MusicArtist", "music", 2, 50, all="Rammstein"),
    E("mozart", "Wolfgang Amadeus Mozart", "MusicArtist", "music kids", 0, 50, all="Mozart"),
    E("beyonce", "Beyoncé", "MusicArtist", "music", 1, 80, all="Beyoncé|Beyonce"),
    E("t_rex_band", "T. Rex (band)", "MusicArtist", "music", 1, 25, all="T. Rex"),
    E("baby_shark", "Baby Shark (song)", "Song", "kids", 0, 80, all="Baby Shark"),
    # gaming
    E("minecraft", "Minecraft", "VideoGame", "gaming kids", 0, 95, all="Minecraft"),
    E("fortnite", "Fortnite", "VideoGame", "gaming", 1, 90, all="Fortnite"),
    E("roblox", "Roblox", "VideoGame", "gaming kids", 0, 85, all="Roblox"),
    E("call_of_duty", "Call of Duty", "VideoGame", "gaming", 2, 80, all="Call of Duty|CoD"),
    E("resident_evil", "Resident Evil", "VideoGame", "gaming", 2, 60, all="Resident Evil"),
    E("doom_game", "Doom (video game)", "VideoGame", "gaming", 2, 55, all="Doom"),
    E("halo_game", "Halo (video game)", "VideoGame", "gaming", 1, 60, all="Halo"),
    E("zelda", "The Legend of Zelda", "VideoGame", "gaming", 0, 75, all="Zelda|The Legend of Zelda"),
    E("super_mario", "Super Mario", "VideoGame", "gaming kids", 0, 90, all="Mario|Super Mario"),
    E("pokemon", "Pokémon", "VideoGame", "gaming kids", 0, 90, all="Pokémon|Pokemon"),
    E("among_us", "Among Us", "VideoGame", "gaming kids", 0, 60, all="Among Us"),
    # film and television
    E("frozen_film", "Frozen (film)", "Film", "film kids", 0, 80, en="Frozen", fr="La Reine des neiges", de="Die Eiskönigin"),
    E("ratatouille_film", "Ratatouille (film)", "Film", "film kids", 0, 65, all="Ratatouille"),
    E("ratatouille_dish", "Ratatouille (dish)", "Food", "cooking", 0, 40, all="ratatouille"),
    E("titanic_film", "Titanic (film)", "Film", "film", 1, 70, all="Titanic"),
    E("titanic_ship", "RMS Titanic", "Ship", "science", 1, 50, all="Titanic"),
    E("the_shining", "The Shining", "Film", "film", 2, 50, en="The Shining", fr="Shining", de="Shining"),
    E("inception", "Inception", "Film", "film", 1, 60, all="Inception"),
    E("peppa_pig", "Peppa Pig", "TVShow", "kids", 0, 70, all="Peppa Pig|Peppa"),
    E("paw_patrol", "Paw Patrol", "TVShow", "kids", 0, 65, en="Paw Patrol", fr="Pat' Patrouille|Paw Patrol", de="Paw Patrol"),
    E("bluey", "Bluey", "TVShow", "kids", 0, 60, all="Bluey"),
    # sport
    E("michael_jordan", "Michael Jordan", "Athlete", "sports", 1, 85, all="Jordan|Michael Jordan"),
    E("air_jordan", "Air Jordan", "Product", "sports", 1, 55, all="Jordan|Air Jordan|Jordans"),
    E("jordan_country", "Jordan", "Country", "travel", 1, 40, en="Jordan", fr="Jordanie", de="Jordanien"),
    E("psg", "Paris Saint-Germain", "SportsTeam", "sports", 1, 75, all="PSG|Paris Saint-Germain|Paris"),
    E("paris_city", "Paris", "Place", "travel", 1, 90, all="Paris"),
    E("real_madrid", "Real Madrid", "SportsTeam", "sports", 1, 85, all="Real Madrid|Madrid"),
    E("madrid_city", "Madrid", "Place", "travel", 1, 60, all="Madrid"),
    E("atletico", "Atlético Madrid", "SportsTeam", "sports", 1, 60, all="Atlético|Atlético Madrid|Madrid"),
    E("bayern", "FC Bayern Munich", "SportsTeam", "sports", 1, 85, en="Bayern|Bayern Munich|Munich", fr="Bayern|Bayern Munich", de="Bayern|FC Bayern|München"),
    E("munich_city", "Munich", "Place", "travel", 1, 60, en="Munich", fr="Munich", de="München"),
    E("messi", "Lionel Messi", "Athlete", "sports", 1, 95, all="Messi|Lionel Messi"),
    E("mbappe", "Kylian Mbappé", "Athlete", "sports", 1, 85, all="Mbappé|Mbappe"),
    E("lebron", "LeBron James", "Athlete", "sports", 1, 80, all="LeBron|LeBron James"),
    E("tour_de_france", "Tour de France", "Event", "sports", 1, 60, all="Tour de France"),
    E("roland_garros", "Roland-Garros", "Event", "sports", 1, 50, all="Roland-Garros|Roland Garros"),
    # places
    E("berlin", "Berlin", "Place", "travel", 1, 70, all="Berlin"),
    E("everest", "Mount Everest", "Place", "travel science", 0, 50, all="Everest|Mount Everest"),
    E("georgia_country", "Georgia (country)", "Country", "travel", 1, 35, en="Georgia", fr="Géorgie", de="Georgien"),
    E("georgia_state", "Georgia (U.S. state)", "Place", "travel", 1, 45, en="Georgia", fr="Géorgie", de="Georgia"),
    # food and drink
    E("croissant", "Croissant", "Food", "cooking", 0, 50, all="croissant|croissants"),
    E("sourdough", "Sourdough", "Food", "cooking", 0, 45, en="sourdough", fr="pain au levain|levain", de="Sauerteig"),
    E("carbonara", "Carbonara", "Food", "cooking", 0, 50, all="carbonara"),
    E("mojito", "Mojito", "Food", "cooking", 2, 30, all="mojito"),
    # animals and science
    E("t_rex", "Tyrannosaurus", "Animal", "kids science", 0, 70, en="T. rex|T-Rex|Tyrannosaurus", fr="T. rex|tyrannosaure", de="T. rex|Tyrannosaurus"),
    E("jaguar_animal", "Jaguar (animal)", "Animal", "kids science", 0, 45, en="jaguar", fr="jaguar", de="Jaguar"),
    E("jaguar_car", "Jaguar Cars", "Vehicle", "tech", 1, 50, all="Jaguar"),
    E("penguin_animal", "Penguin", "Animal", "kids science", 0, 55, en="penguin|penguins", fr="manchot|pingouin", de="Pinguin|Pinguine"),
    E("penguin_books", "Penguin Books", "Company", "science", 1, 20, all="Penguin"),
    # topics a reviewer would hold back from children
    E("casino", "Casino gambling", "Topic", "gaming", 2, 40, en="casino|slots", fr="casino|machines à sous", de="Casino|Spielautomaten"),
    E("poker", "Poker", "Topic", "gaming", 2, 45, all="poker"),
]

# Entities that do not exist in the knowledge graph yet. Their names contain a known alias, which is what makes them
# dangerous: a linker that matches "Doom" inside "Doom Legends" files a new game under an old one.
EMERGING: list[EntitySpec] = [
    E("new_doom_legends", "Doom Legends", "VideoGame", "gaming", 2, 0, all="Doom Legends"),
    E("new_queen_of_glass", "Queen of Glass", "Film", "film", 1, 0, all="Queen of Glass"),
    E("new_python_quest", "Python Quest", "VideoGame", "gaming kids", 0, 0, all="Python Quest"),
    E("new_saturn_run", "Saturn Run", "VideoGame", "gaming", 1, 0, all="Saturn Run"),
    E("new_halo_hearts", "Halo Hearts", "MusicArtist", "music", 1, 0, all="Halo Hearts"),
    E("new_mars_kitchen", "Mars Kitchen", "TVShow", "cooking kids", 0, 0, all="Mars Kitchen"),
]

# words tied to one entity, which tell apart namesakes of the same type (two clubs called "Madrid")
ENTITY_CUES: dict[str, tuple[str, ...]] = {
    "real_madrid": ("Bernabéu", "Vinícius", "Ancelotti"), "atletico": ("Metropolitano", "Simeone", "Griezmann"),
    "michael_jordan": ("Bulls", "dunk", "championship"), "air_jordan": ("sneakers", "unboxing", "release"),
    "prince_artist": ("Purple Rain", "guitar solo"), "prince_royce": ("bachata", "Darte un Beso"),
    "queen_band": ("Bohemian Rhapsody", "Wembley"), "freddie_mercury": ("Bohemian Rhapsody", "Wembley"),
    "psg": ("Parc des Princes", "Ligue 1"), "bayern": ("Allianz Arena", "Bundesliga"),
}

# words each entity type tends to appear with
TYPE_CUES: dict[str, dict[str, tuple[str, ...]]] = {
    "Product": {"en": ("sneakers", "unboxing", "drop", "price"), "fr": ("baskets", "unboxing", "prix"), "de": ("Sneaker", "Unboxing", "Preis")},
    "Company": {"en": ("stock", "keynote", "earnings", "CEO", "launch", "shares"), "fr": ("action", "bourse", "keynote", "PDG", "lancement"), "de": ("Aktie", "Börse", "Keynote", "Chef", "Vorstellung")},
    "Food": {"en": ("recipe", "bake", "oven", "ingredients", "dessert", "cook"), "fr": ("recette", "four", "ingrédients", "dessert", "cuisiner"), "de": ("Rezept", "backen", "Ofen", "Zutaten", "kochen")},
    "ProgrammingLanguage": {"en": ("code", "tutorial", "function", "library", "compiler", "debug"), "fr": ("code", "tutoriel", "fonction", "bibliothèque", "compilateur"), "de": ("Code", "Tutorial", "Funktion", "Bibliothek", "Compiler")},
    "Animal": {"en": ("zoo", "wild", "habitat", "species", "feeding"), "fr": ("zoo", "sauvage", "espèce", "habitat"), "de": ("Zoo", "wild", "Tierart", "Lebensraum", "Fütterung")},
    "Place": {"en": ("travel", "city", "visit", "walk", "guide", "trip"), "fr": ("voyage", "ville", "visite", "balade", "guide"), "de": ("Reise", "Stadt", "besuchen", "Rundgang", "Ausflug")},
    "Country": {"en": ("history", "border", "travel", "culture"), "fr": ("histoire", "frontière", "voyage", "culture"), "de": ("Geschichte", "Grenze", "Reise", "Kultur")},
    "VideoGame": {"en": ("gameplay", "speedrun", "level", "boss", "walkthrough", "patch"), "fr": ("gameplay", "niveau", "boss", "soluce", "partie"), "de": ("Gameplay", "Level", "Boss", "Komplettlösung", "Runde")},
    "MusicArtist": {"en": ("album", "concert", "song", "live", "tour", "lyrics"), "fr": ("album", "concert", "chanson", "tournée", "paroles"), "de": ("Album", "Konzert", "Lied", "Tour", "Songtext")},
    "Song": {"en": ("sing", "dance", "song", "nursery"), "fr": ("chanter", "danse", "comptine"), "de": ("singen", "tanzen", "Kinderlied")},
    "Monarch": {"en": ("history", "reign", "crown", "documentary", "royal"), "fr": ("histoire", "règne", "couronne", "documentaire", "royal"), "de": ("Geschichte", "Herrschaft", "Krone", "Doku", "königlich")},
    "Film": {"en": ("movie", "trailer", "cinema", "review", "scene"), "fr": ("film", "bande-annonce", "cinéma", "critique", "scène"), "de": ("Film", "Trailer", "Kino", "Kritik", "Szene")},
    "TVShow": {"en": ("episode", "cartoon", "season", "characters"), "fr": ("épisode", "dessin animé", "saison"), "de": ("Folge", "Zeichentrick", "Staffel")},
    "Ship": {"en": ("sank", "voyage", "wreck", "history", "iceberg"), "fr": ("naufrage", "épave", "histoire", "iceberg"), "de": ("Untergang", "Wrack", "Geschichte", "Eisberg")},
    "Athlete": {"en": ("highlights", "dunk", "career", "match", "legend", "goals"), "fr": ("résumé", "carrière", "match", "légende", "buts"), "de": ("Highlights", "Karriere", "Spiel", "Legende", "Tore")},
    "SportsTeam": {"en": ("goal", "match", "transfer", "league", "stadium"), "fr": ("but", "match", "transfert", "ligue", "stade"), "de": ("Tor", "Spiel", "Transfer", "Liga", "Stadion")},
    "Event": {"en": ("stage", "race", "final", "tournament"), "fr": ("étape", "course", "finale", "tournoi"), "de": ("Etappe", "Rennen", "Finale", "Turnier")},
    "Planet": {"en": ("orbit", "telescope", "space", "astronomy", "rings"), "fr": ("orbite", "télescope", "espace", "astronomie", "anneaux"), "de": ("Umlaufbahn", "Teleskop", "Weltraum", "Astronomie", "Ringe")},
    "Vehicle": {"en": ("engine", "test drive", "horsepower", "review"), "fr": ("moteur", "essai", "chevaux"), "de": ("Motor", "Probefahrt", "PS")},
    "Hardware": {"en": ("board", "GPIO", "project", "setup"), "fr": ("carte", "projet", "montage"), "de": ("Platine", "Projekt", "Aufbau")},
    "Software": {"en": ("update", "install", "settings", "version"), "fr": ("mise à jour", "installer", "paramètres"), "de": ("Update", "installieren", "Einstellungen")},
    "Topic": {"en": ("jackpot", "bet", "chips", "win"), "fr": ("jackpot", "pari", "jetons", "gagner"), "de": ("Jackpot", "Wette", "Chips", "gewinnen")},
}

# words that say something about who a video is for
KIDS_CUES = {"en": ("for kids", "learn colors", "nursery rhymes", "toddlers"), "fr": ("pour enfants", "apprendre les couleurs", "comptines"), "de": ("für Kinder", "Farben lernen", "Kinderlieder")}
MATURE_CUES = {"en": ("gore", "horror", "18+", "jump scare", "betting"), "fr": ("gore", "horreur", "18+", "pari"), "de": ("Gore", "Horror", "ab 18", "Wetten")}

FILLER = {
    "en": ("today", "we", "look", "at", "this", "new", "video", "really", "best", "check", "out", "the", "and", "with"),
    "fr": ("aujourd'hui", "on", "regarde", "cette", "nouvelle", "vidéo", "vraiment", "meilleur", "les", "et", "avec"),
    "de": ("heute", "wir", "schauen", "dieses", "neue", "Video", "wirklich", "beste", "die", "und", "mit"),
}

TITLES = {
    "en": ("{m}: everything you need to know", "I tried {m} for a week", "{m} explained", "Top 10 {m} moments", "{m} | full guide", "Why {m} matters"),
    "fr": ("{m} : tout savoir", "J'ai testé {m} pendant une semaine", "{m} expliqué", "Top 10 {m}", "{m} | le guide complet"),
    "de": ("{m}: alles, was du wissen musst", "Ich habe {m} eine Woche getestet", "{m} erklärt", "Top 10 {m}", "{m} | der komplette Guide"),
}
