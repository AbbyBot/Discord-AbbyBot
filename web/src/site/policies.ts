import type { Locale } from "../api";

interface Document {
  title: string;
  intro: string;
  sections: [title: string, points: string[]][];
}

type Documents = Record<"bot-policies" | "user-responsibilities", Document>;

const en: Documents = {
  "bot-policies": {
    title: "Bot policies",
    intro: "How AbbyBot works, what she stores and what you can expect from her.",
    sections: [
      [
        "What AbbyBot stores about you",
        [
          "Your Discord ID and username, and in which of the servers she shares with you you are: your name there and when you joined.",
          "Your birthday, only the day and the month, if you choose to give it. Members of the servers you share can see it.",
          "How many times you mentioned her recently, so that she can get angry and forgive you.",
          "The warnings that a server’s moderators gave you, with their reason.",
          "Pictures you send to /image, for about a day, to apply the effect.",
          "If you sign in to the dashboard, a session with the access that Discord gives us: your profile and your list of servers. It ends when you log out or when it expires.",
        ],
      ],
      [
        "What she stores about a server",
        [
          "Its ID, name, owner and number of members, its settings, and who changed them in the dashboard.",
          "Logs are posted in the channel the server chooses, not stored by us. They never include the text of a message.",
          "The people who run AbbyBot have a private panel to look after her. It shows the servers she is in, with their owner’s ID, number of members, language, what is turned on and whether something is failing. It does not show who the members are or what they do.",
          "When something fails, we store which error it was, in which part of AbbyBot and in which servers, for 30 days after the last time. We also count how many times a day each command is used, in all servers together, for a year. Neither includes who was involved or what they wrote.",
        ],
      ],
      [
        "Who else receives something",
        [
          "To answer some commands, AbbyBot asks other services: AniList (anime, manga and characters), Open-Meteo (weather), The Cat API and Dog CEO (animals) and nekos.best (GIFs). They receive what is being searched, not who searches it.",
          "With /radio, AbbyBot plays LISTEN.moe. The station receives her connection, not who is listening. AbbyBot does not listen to or record what is said in the channel.",
          "We do not sell your data or use it for advertising.",
        ],
      ],
      [
        "Leaving and erasing your data",
        [
          "Use /privacy leave in Discord, or your profile in the dashboard. AbbyBot erases what she knows about you and ignores you in every server until you come back.",
          "Moderation is the exception: each server keeps the warnings it gave you, and its moderation log may still mention you.",
          "When a server removes AbbyBot, its data is deleted after 30 days.",
          "We may remove AbbyBot from a server, or block it, for example because of abuse. We keep the name and ID of a blocked server and the reason while it is blocked, and a record of what our team did for a year.",
        ],
      ],
      [
        "Name and image",
        [
          "The name is written AbbyBot. The character she plays is called Abigail “Abby” Monroe.",
          "The character is a minor. Using her image in sexual or otherwise inappropriate contexts is forbidden.",
          "Her image and colours may not be used to promote illegal activities or anything that violates the rights of others. The rights to the artwork belong to the project and to its artists.",
          "Projects with a similar name are not considered plagiarism, unless they use the exact name.",
        ],
      ],
      [
        "Code, contributions and availability",
        [
          "The source code is published under the MIT licence. The licence of the code does not cover the character or the artwork.",
          "Contributions, in money or in art, are voluntary.",
          "AbbyBot is offered as is, without warranties. We cannot promise that she will always be available, and we are not liable for damages caused by using her or by not being able to.",
        ],
      ],
      ["Changes", ["These policies may change along with AbbyBot. The current version is always on this page."]],
    ],
  },
  "user-responsibilities": {
    title: "User responsibilities",
    intro: "What we ask of those who use AbbyBot, so that she is good company for everyone.",
    sections: [
      [
        "Living together",
        [
          "Be respectful. No harassment, no discrimination.",
          "Do not share offensive or inappropriate content through her, including in the messages you configure.",
          "Follow the rules of each server and what its moderators say, as well as Discord’s own rules.",
          "Do not use her for spam or to disturb others.",
        ],
      ],
      [
        "If you manage a server",
        [
          "The messages, roles and penalties that you configure are your decision. Check them with a test before turning them on.",
          "Use the moderation commands fairly. Warnings are kept even if the person stops taking part in AbbyBot.",
        ],
      ],
      [
        "Your data and that of others",
        [
          "Do not publish anyone’s personal or sensitive information, yours included.",
          "Only send to /image pictures that you have the right to use.",
          "You can see and erase what AbbyBot stores about you whenever you want.",
        ],
      ],
      [
        "Abuse",
        [
          "Using AbbyBot to harass, intimidate or harm people or communities is forbidden, and so is trying to break her or overload her.",
          "We can block access to AbbyBot in case of abuse, and report serious cases to the server’s administrators or to Discord.",
          "If you see misuse or something that does not work, write to us.",
        ],
      ],
      [
        "In the end",
        [
          "Each person is responsible for what they do with AbbyBot. If you do not agree with these rules, please do not use her.",
        ],
      ],
    ],
  },
};

const es: Documents = {
  "bot-policies": {
    title: "Políticas del bot",
    intro: "Cómo funciona AbbyBot, qué guarda y qué puedes esperar de ella.",
    sections: [
      [
        "Qué guarda AbbyBot sobre ti",
        [
          "Tu ID y tu nombre de usuario de Discord, y en cuáles de los servidores que comparten estás: tu nombre ahí y cuándo entraste.",
          "Tu cumpleaños, solo el día y el mes, si decides darlo. Los miembros de los servidores que comparten pueden verlo.",
          "Cuántas veces la mencionaste hace poco, para poder enojarse y perdonarte.",
          "Las advertencias que te dio la moderación de un servidor, con su motivo.",
          "Las imágenes que envías a /image, durante un día aproximadamente, para aplicar el efecto.",
          "Si entras al panel, una sesión con el acceso que nos da Discord: tu perfil y tu lista de servidores. Termina cuando cierras sesión o cuando vence.",
        ],
      ],
      [
        "Qué guarda sobre un servidor",
        [
          "Su ID, nombre, dueño y cantidad de miembros, sus ajustes, y quién los cambió en el panel.",
          "Los logs se publican en el canal que elija el servidor; nosotros no los guardamos. Nunca incluyen el texto de un mensaje.",
          "Quienes administran AbbyBot tienen un panel privado para cuidarla. Muestra los servidores donde está, con el ID del dueño, la cantidad de miembros, el idioma, qué tienen activado y si algo falla. No muestra quiénes son los miembros ni lo que hacen.",
          "Cuando algo falla, guardamos qué error fue, en qué parte de AbbyBot y en qué servidores, hasta 30 días después de la última vez. También contamos cuántas veces al día se usa cada comando, en todos los servidores juntos, durante un año. En ningún caso guardamos quién fue ni qué escribió.",
        ],
      ],
      [
        "Quién más recibe algo",
        [
          "Para responder algunos comandos, AbbyBot consulta otros servicios: AniList (anime, manga y personajes), Open-Meteo (clima), The Cat API y Dog CEO (animales) y nekos.best (GIF). Reciben lo que se busca, no quién lo busca.",
          "Con /radio, AbbyBot transmite LISTEN.moe. La radio recibe la conexión de ella, no quién escucha. AbbyBot no escucha ni graba lo que se dice en el canal.",
          "No vendemos tus datos ni los usamos para publicidad.",
        ],
      ],
      [
        "Salir y borrar tus datos",
        [
          "Usa /privacy leave en Discord, o tu perfil en el panel. AbbyBot borra lo que sabe de ti y te ignora en todos los servidores hasta que vuelvas.",
          "La moderación es la excepción: cada servidor conserva las advertencias que te dio, y su log de moderación todavía puede mencionarte.",
          "Cuando un servidor saca a AbbyBot, sus datos se eliminan a los 30 días.",
          "Podemos sacar a AbbyBot de un servidor o bloquearlo, por ejemplo por abuso. Guardamos el nombre y el ID del servidor bloqueado, y el motivo, mientras siga bloqueado, y un registro de lo que hizo nuestro equipo durante un año.",
        ],
      ],
      [
        "Nombre e imagen",
        [
          "El nombre se escribe AbbyBot. El personaje que interpreta se llama Abigail «Abby» Monroe.",
          "El personaje es menor de edad. Está prohibido usar su imagen en contextos sexuales o inapropiados de cualquier tipo.",
          "Su imagen y sus colores no pueden usarse para promover actividades ilegales ni nada que viole derechos de otros. Los derechos de las ilustraciones son del proyecto y de sus artistas.",
          "Los proyectos con un nombre parecido no se consideran plagio, salvo que usen el nombre exacto.",
        ],
      ],
      [
        "Código, contribuciones y disponibilidad",
        [
          "El código fuente se publica con la licencia MIT. La licencia del código no cubre al personaje ni las ilustraciones.",
          "Las contribuciones, en dinero o en arte, son voluntarias.",
          "AbbyBot se ofrece tal como está, sin garantías. No podemos prometer que esté siempre disponible, ni respondemos por daños causados por usarla o por no poder hacerlo.",
        ],
      ],
      ["Cambios", ["Estas políticas pueden cambiar junto con AbbyBot. La versión vigente siempre está en esta página."]],
    ],
  },
  "user-responsibilities": {
    title: "Responsabilidades del usuario",
    intro: "Lo que pedimos a quienes usan AbbyBot, para que sea buena compañía para todos.",
    sections: [
      [
        "Convivencia",
        [
          "Trata a los demás con respeto. Sin acoso ni discriminación.",
          "No compartas contenido ofensivo o inapropiado a través de ella, tampoco en los mensajes que configures.",
          "Sigue las reglas de cada servidor y lo que diga su moderación, además de las reglas de Discord.",
          "No la uses para hacer spam ni para molestar.",
        ],
      ],
      [
        "Si administras un servidor",
        [
          "Los mensajes, roles y sanciones que configures son decisión tuya. Revísalos con una prueba antes de activarlos.",
          "Usa los comandos de moderación con justicia. Las advertencias se conservan aunque la persona deje de participar en AbbyBot.",
        ],
      ],
      [
        "Tus datos y los de otros",
        [
          "No publiques información personal o sensible de nadie, tampoco la tuya.",
          "Envía a /image solo imágenes que tengas derecho a usar.",
          "Puedes ver y borrar lo que AbbyBot guarda sobre ti cuando quieras.",
        ],
      ],
      [
        "Abusos",
        [
          "Está prohibido usar AbbyBot para acosar, intimidar o dañar a personas o comunidades, y también intentar romperla o saturarla.",
          "Podemos bloquear el acceso a AbbyBot en caso de abuso, y denunciar los casos graves ante la administración del servidor o ante Discord.",
          "Si ves un mal uso o algo que no funciona, escríbenos.",
        ],
      ],
      [
        "Al final",
        [
          "Cada persona es responsable de lo que hace con AbbyBot. Si no estás de acuerdo con estas reglas, por favor no la uses.",
        ],
      ],
    ],
  },
};

export const policies: Record<Locale, Documents> = { en, es };
