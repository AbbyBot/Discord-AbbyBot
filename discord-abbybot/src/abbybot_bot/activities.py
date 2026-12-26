"""What AbbyBot appears to be doing in her profile. Add as many as you like.

Discord translates the verb to the language of each user ("Watching...", "Viendo..."), but not
the rest: stick to proper names.
"""

import random
from collections.abc import Iterator, Mapping, Sequence

from discord import Activity, ActivityType

ACTIVITIES: Mapping[ActivityType, Sequence[str]] = {
    ActivityType.watching: (
        # Girls, bands and tea
        "Bocchi the Rock!",
        "K-On!",
        "Girls Band Cry",
        "Lucky Star",
        "Azumanga Daioh",
        "Nichijou",
        "Yuru Camp",
        "A Place Further than the Universe",
        "Cardcaptor Sakura",
        "Sailor Moon",
        "Puella Magi Madoka Magica",
        # The end of the world, her speciality
        "School-Live!",
        "Girls' Last Tour",
        "Highschool of the Dead",
        "Zom 100",
        "Zombie Land Saga",
        "Dr. Stone",
        "Attack on Titan",
        "The Walking Dead",
        "Shaun of the Dead",
        # Classics
        "Neon Genesis Evangelion",
        "Cowboy Bebop",
        "Serial Experiments Lain",
        "Ghost in the Shell",
        "Akira",
        "Perfect Blue",
        "Dragon Ball Z",
        "Saint Seiya",
        "Yu Yu Hakusho",
        "Ranma 1/2",
        "Inuyasha",
        "Naruto",
        "One Piece",
        "Death Note",
        "Fullmetal Alchemist: Brotherhood",
        "The Melancholy of Haruhi Suzumiya",
        "Steins;Gate",
        "Code Geass",
        "Hunter x Hunter",
        "JoJo's Bizarre Adventure",
        # Newer ones
        "Frieren: Beyond Journey's End",
        "Spy x Family",
        "Chainsaw Man",
        "Jujutsu Kaisen",
        "Mob Psycho 100",
        "One Punch Man",
        "Delicious in Dungeon",
        "Oshi no Ko",
        "Kaguya-sama: Love Is War",
        "Dandadan",
        # Ghibli and company
        "Spirited Away",
        "My Neighbor Totoro",
        "Howl's Moving Castle",
        "Princess Mononoke",
        "Your Name.",
        # Not only anime
        "Star Wars",
        "The Lord of the Rings",
        "The Matrix",
        "Back to the Future",
        "Doctor Who",
        "Avatar: The Last Airbender",
        "Arcane",
    ),
    ActivityType.playing: (
        # Practice for the end of the world
        "Project Zomboid",
        "The Last of Us",
        "Left 4 Dead 2",
        "Resident Evil 4",
        "Silent Hill 2",
        "Fallout: New Vegas",
        "Don't Starve",
        "Death Stranding",
        "7 Days to Die",
        # To relax afterwards
        "Stardew Valley",
        "Animal Crossing",
        "Minecraft",
        "Terraria",
        "Tetris",
        # Big adventures
        "The Legend of Zelda: Ocarina of Time",
        "Final Fantasy VII",
        "Chrono Trigger",
        "Persona 5",
        "NieR: Automata",
        "Undertale",
        "EarthBound",
        "Hollow Knight",
        "Celeste",
        "Dark Souls",
        "Elden Ring",
        "Metal Gear Solid",
        "Half-Life 2",
        "Portal 2",
        "Pokémon Emerald",
        "DOOM",
        # Rhythm and visual novels
        "osu!",
        "Hatsune Miku: Project DIVA",
        "Danganronpa",
        "Doki Doki Literature Club!",
        "Ace Attorney",
        "Touhou Project",
    ),
    ActivityType.listening: (
        "Kessoku Band",
        "Ho-kago Tea Time",
        "TOGENASHI TOGEARI",
        "Hatsune Miku",
        "Kasane Teto",
        "YOASOBI",
        "ASIAN KUNG-FU GENERATION",
        "RADWIMPS",
        "LiSA",
        "Ado",
        "Yoko Kanno",
        "Joe Hisaishi",
        "A Cruel Angel's Thesis",
        "Tank!",
        "Bad Apple!!",
        "Megalovania",
    ),
    ActivityType.competing: (
        "Tenkaichi Budokai",
        "Chunin Exams",
        "Mario Kart",
        "Super Smash Bros.",
        "Yu-Gi-Oh!",
    ),
}


def shuffled_activities() -> Iterator[Activity]:
    """Forever, in random order, and none comes back until all the others have been shown."""
    deck = [Activity(type=kind, name=name) for kind, names in ACTIVITIES.items() for name in names]
    last = None
    while True:
        random.shuffle(deck)
        if deck[0] is last:  # the end of one round and the start of the next
            deck.append(deck.pop(0))
        yield from deck
        last = deck[-1]
