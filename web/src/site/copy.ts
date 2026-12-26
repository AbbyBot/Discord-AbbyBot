import type { Locale } from "../api";
import type { Message, PanelCopy } from "./captures";

export interface Shot {
  label: string;
  channel: string;
  messages: Message[];
}

export const FEATURES = [
  "welcome",
  "birthdays",
  "games",
  "anime",
  "weather",
  "moderation",
  "logs",
  "dashboard",
] as const;
export type FeatureId = (typeof FEATURES)[number];
export type FeatureGroup = "community" | "fun" | "admin";

/** What does not depend on the language. */
export const FEATURE_INFO: Record<FeatureId, { group: FeatureGroup; commands: string[] }> = {
  welcome: { group: "community", commands: [] },
  birthdays: { group: "community", commands: ["birthday set", "birthday remove", "birthday upcoming"] },
  games: { group: "fun", commands: ["rockpaperscissors", "react", "animal", "image"] },
  anime: { group: "fun", commands: ["anime", "manga", "character"] },
  weather: { group: "fun", commands: ["weather"] },
  moderation: {
    group: "admin",
    commands: ["warn", "warnings", "unwarn", "timeout", "untimeout", "kick", "ban", "unban", "clear"],
  },
  logs: { group: "admin", commands: [] },
  dashboard: { group: "admin", commands: [] },
};

interface Feature {
  title: string;
  text: string;
  about: string[];
  steps: string[];
}

interface Copy {
  nav: Record<"home" | "features" | "commands" | "status" | "community" | "panel" | "language" | "you", string>;
  app: string;
  strip: string;
  motion: Record<"pause" | "play", string>;
  slogan: string;
  tagline: string;
  news: { label: string; text: string; link: string };
  add: string;
  home: Record<"title" | "text" | "featured" | "see" | "more" | "all", string>;
  features: Record<
    "title" | "text" | "filter" | "every" | "details" | "about" | "start" | "commands" | "related" | "next",
    string
  > & { groups: Record<FeatureGroup, string> };
  corner: Record<"title" | "lead" | "sub" | "text", string>;
  explore: string;
  members: string;
  jokes: { title: string; another: string; list: string[] };
  community: Record<"title" | "text" | "team" | "follow" | "character" | "story", string> & {
    roles: string[];
    links: Record<"github" | "instagram" | "discord" | "mail", string>;
  };
  footer: Record<"rules" | "policies" | "responsibilities" | "made" | "rights", string>;
  commands: Record<"title" | "text" | "find" | "search" | "none" | "needs" | "optional" | "every", string> & {
    groups: Record<string, string>;
  };
  status: Record<
    "title" | "checking" | "online" | "offline" | "unknown" | "text" | "latency" | "servers" | "members",
    string
  >;
  missing: Record<"title" | "text" | "back", string>;
  feature: Record<FeatureId, Feature>;
  shots: Record<Exclude<FeatureId, "dashboard">, Shot[]>;
  dashboard: PanelCopy;
}

const en: Copy = {
  nav: {
    home: "Home",
    features: "Features",
    commands: "Commands",
    status: "Status",
    community: "Community",
    panel: "Dashboard",
    language: "Español",
    you: "You are here",
  },
  app: "APP",
  strip: "Discord bot, in English and Spanish",
  motion: { pause: "Pause animations", play: "Play animations" },
  slogan: "The server is calm. Mostly.",
  tagline: "Company, games and order for your Discord server.",
  news: { label: "New", text: "Tell AbbyBot your birthday, in Discord or in your profile.", link: "Go to my profile" },
  add: "Add to Discord",
  home: {
    title: "Welcome to AbbyBot’s place",
    text: "She greets newcomers, remembers birthdays, plays with your people and keeps order.",
    featured: "Featured",
    see: "See the feature",
    more: "More things she does",
    all: "All features",
  },
  features: {
    title: "Everything she can do",
    text: "Choose one to see how it works and how to start.",
    filter: "Show",
    every: "All",
    groups: { community: "Community", fun: "Fun", admin: "Administration" },
    details: "Details",
    about: "About this feature",
    start: "How to start",
    commands: "Its commands",
    related: "You may also like",
    next: "Open the dashboard",
  },
  corner: {
    title: "AbbyBot’s corner",
    lead: "Someone is always awake.",
    sub: "It is almost always her.",
    text: "Add her to your server, choose what she does and leave the rest to her.",
  },
  explore: "Explore the site",
  members: "Members she looks after",
  jokes: { title: "What she can’t do", another: "Another one", list: [
      "Win the lottery for you.",
      "Plan world domination.",
      "Beat ZUN at Touhou.",
      "Teach you to use the Force.",
      "Get a new Playboi Carti album out.",
      "Bring back Satoru Gojo.",
      "Defeat Thanos in a dance battle.",
      "Improve your gacha luck.",
      "Find the secret ending of your life.",
      "Get you a call back from the Avengers.",
      "Brew coffee. The one she drinks isn’t hers either.",
      "Watch all of One Piece in a weekend.",
    ] },
  community: {
    title: "The people and the project",
    text: "AbbyBot is an open-source project made by a small team.",
    team: "Who makes her",
    roles: ["Project lead and development", "Development", "Art"],
    follow: "Follow the project",
    links: { github: "The source code", instagram: "News and drawings", discord: "Our Discord server", mail: "Write to us" },
    character: "The character",
    story: "AbbyBot plays Abigail “Abby” Monroe, a character created for this project. She is patient, up to a point: mention her too many times and you will see.",
  },
  footer: {
    rules: "Rules",
    policies: "Bot policies",
    responsibilities: "User responsibilities",
    made: "A project by",
    rights: "AbbyBotProject. AbbyBot is not affiliated with Discord.",
  },
  commands: {
    title: "Every command",
    text: "Type / in Discord and she will help you fill in the rest.",
    find: "Find a command",
    search: "Birthday, ban, anime…",
    none: "No command matches “{query}”.",
    needs: "Needs: {permission}",
    optional: "optional",
    every: "All",
    groups: { everyday: "Everyday", fun: "Fun", moderation: "Moderation", privacy: "Privacy" },
  },
  status: {
    title: "Is she awake?",
    checking: "Checking…",
    online: "Yes. AbbyBot is online",
    offline: "No. AbbyBot is offline",
    unknown: "We could not find out",
    text: "This page checks by itself every minute.",
    latency: "Response time",
    servers: "Servers",
    members: "Members in them",
  },
  missing: {
    title: "This page is not here",
    text: "AbbyBot looked everywhere. Maybe the address has a typo, or the page is from the old website.",
    back: "Back to the start",
  },
  feature: {
    welcome: {"title": "Welcomes and roles", "text": "Nobody walks in without a greeting.", "about": ["AbbyBot greets each new member in the channel you choose, by direct message, or both. She can also say goodbye to those who leave.", "She gives them their roles on arrival. If your server has a rules screening, she waits until they accept it.", "If a crowd arrives at once she sums it up in one message instead of flooding the chat."], "steps": ["Choose a channel in Welcome and write your message, or keep hers.", "Pick the roles in Automatic roles. AbbyBot’s role must be above them.", "Send yourself a test before saving."]},
    birthdays: {"title": "Birthdays", "text": "Everyone tells her their day; she does the rest.", "about": ["Each person gives their own birthday, only the day and the month. AbbyBot congratulates them once, at the hour you choose and on your server’s clock.", "If she was away at that hour, she does it as soon as she is back that same day. Those born on February 29 are congratulated on the 28th when there is no 29th."], "steps": ["Turn on Birthdays and choose the channel, the hour and the time zone.", "Tell your people to use /birthday set, or to open their profile in the dashboard."]},
    games: {"title": "Games and reactions", "text": "A rival who always has time.", "about": ["Challenge her to rock, paper, scissors, react with an anime GIF, alone or to someone, or apply an effect to a picture.", "And if someone needs cheering up, she has photos of cats and dogs."], "steps": ["Nothing to set up. Type / and choose."]},
    anime: {"title": "Anime and manga", "text": "Settle the argument without leaving the chat.", "about": ["Look up an anime, a manga or a character: type, status, score, episodes, studio and genres, with data from AniList."], "steps": ["Nothing to set up. Type /anime and start writing the name."]},
    weather: {"title": "Weather", "text": "Umbrella or no umbrella.", "about": ["The weather of any city now and in the next days, with data from Open-Meteo."], "steps": ["Nothing to set up. Type /weather and the city."]},
    moderation: {"title": "Moderation", "text": "The same rules for everyone.", "about": ["Warnings, timeouts, kicks, bans and bulk deletion. Each command is only for those who already have that permission in Discord, and respects the order of the roles.", "Warnings add up: you decide from how many on there is a timeout, a kick or a ban. The person receives a direct message with the reason."], "steps": ["Review Moderation in the dashboard and set the automatic penalties.", "Give AbbyBot the permissions she needs. The overview tells you which ones are missing."]},
    logs: {"title": "Logs", "text": "What happened while you were away.", "about": ["Five separate logs: moderation, members, messages, server and voice. Each has its own channel and its own events, and message and voice logs can ignore channels.", "The message log never includes the text: only whose it was, where and when."], "steps": ["Create a private channel for your team.", "Turn on the logs you want in the dashboard and send a test."]},
    dashboard: {"title": "The dashboard", "text": "Everything from the browser, with nothing to memorise.", "about": ["Sign in with Discord and set up each server you manage. You see a preview of each message and can send a real test before saving.", "The overview warns you of deleted channels and missing permissions, and the history remembers who changed what."], "steps": ["Add AbbyBot to your server.", "Sign in with the Discord account that owns or administers it."]},
  },
  shots: {
    welcome: [{
      label: "AbbyBot welcomes Ren as member number 128 and Vale says hello.",
      channel: "welcome",
      messages: [
        {
          by: "abby",
          at: "12:00",
          text: "@Ren",
          embed: { text: "Welcome to **Kessoku Fans**, @Ren! You are member number 128.", thumb: "ren" },
        },
        { by: "vale", at: "12:01", text: "hi Ren! the good stuff is in #music" },
      ],
    }],
    birthdays: [{
      label: "AbbyBot wishes Mika a happy birthday in the general channel, and Leo joins in.",
      channel: "general",
      messages: [
        { by: "abby", at: "09:00", embed: { text: "Happy birthday, @Mika! Have a great day. 🎂", thumb: "mika" } },
        { by: "leo", at: "09:02", text: "happy birthday!! cake tonight?" },
        { by: "mika", at: "09:04", text: "you remembered 😭" },
      ],
    }],
    games: [{
      label: "Leo plays rock, paper, scissors against AbbyBot and loses.",
      channel: "games",
      messages: [
        {
          by: "abby",
          at: "17:08",
          used: ["leo", "**Leo** used **/rockpaperscissors**"],
          text: "You chose **Rock**.\nHmm... I'll choose...\n**Paper**!\nYou lose! You chose Rock and I chose Paper. I won this time.",
        },
        { by: "leo", at: "17:09", text: "best of three" },
      ],
    }],
    anime: [{
      label: "Vale looks up the anime Bocchi the Rock! with AbbyBot.",
      channel: "anime",
      messages: [
        {
          by: "abby",
          at: "17:20",
          used: ["vale", "**Vale** used **/anime**"],
          embed: {
            title: "Bocchi the Rock!",
            fields: [
              ["Type", "TV series"],
              ["Status", "Finished"],
              ["Episodes", "12"],
              ["Genres", "Comedy, Music, Slice of Life"],
            ],
          },
        },
      ],
    }],
    weather: [{
      label: "Ren asks AbbyBot for the weather in Santiago.",
      channel: "general",
      messages: [
        {
          by: "abby",
          at: "08:10",
          used: ["ren", "**Ren** used **/weather**"],
          embed: {
            title: "Santiago, Chile",
            text: "☀️ **24 °C**, clear sky",
            fields: [
              ["Feels like", "23 °C"],
              ["Humidity", "41 %"],
              ["Wind", "11 km/h"],
            ],
          },
        },
      ],
    }],
    moderation: [{
      label: "Mika warns a member and AbbyBot counts three warnings.",
      channel: "general",
      messages: [
        {
          by: "abby",
          at: "20:14",
          used: ["mika", "**Mika** used **/warn**"],
          text: "@Troll got a warning. Total: **3**.\n@Troll is in timeout for 1 hour.",
        },
        { by: "ren", at: "20:15", text: "peace at last" },
      ],
    }, {
      label: "The moderation log shows who gave the warning and why.",
      channel: "mod-log",
      messages: [
        {
          by: "abby",
          at: "20:14",
          embed: {
            title: "Member warned",
            fields: [
              ["User", "@Troll"],
              ["Moderator", "@Mika"],
              ["Reason", "Selling tickets in every channel"],
              ["Warnings", "3"],
            ],
          },
        },
      ],
    }],
    logs: [{
      label: "The message log says whose message was deleted and where, without its text.",
      channel: "message-log",
      messages: [
        {
          by: "abby",
          at: "18:32",
          embed: {
            title: "Message deleted",
            fields: [
              ["User", "@Leo"],
              ["Channel", "#general"],
              ["Sent", "Today at 18:31"],
            ],
          },
        },
      ],
    }, {
      label: "The moderation log shows who gave the warning and why.",
      channel: "mod-log",
      messages: [
        {
          by: "abby",
          at: "20:14",
          embed: {
            title: "Member warned",
            fields: [
              ["User", "@Troll"],
              ["Moderator", "@Mika"],
              ["Reason", "Selling tickets in every channel"],
              ["Warnings", "3"],
            ],
          },
        },
      ],
    }],
  },
  dashboard: {
      label: "The dashboard, with the welcome message being edited next to its preview.",
      server: "Kessoku Fans",
      nav: ["Overview", "Welcome", "Goodbye", "Birthdays", "Moderation", "Logs", "History"],
      title: "Welcome",
      text: "Greet the people who join.",
      message: "Message in a channel",
      channelLabel: "Channel",
      channel: "welcome",
      messageLabel: "Message",
      template: "Hi {user_mention}! Grab a drink and make yourself at home in {server}.",
      previewLabel: "Preview",
      preview: "Hi @Ren! Grab a drink and make yourself at home in Kessoku Fans.",
      test: "Send a test",
      pending: "You have unsaved changes",
      discard: "Discard",
      save: "Save changes",
    },
};

const es: Copy = {
  nav: {
    home: "Inicio",
    features: "Funciones",
    commands: "Comandos",
    status: "Estado",
    community: "Comunidad",
    panel: "Panel",
    language: "English",
    you: "Estás aquí",
  },
  app: "APP",
  strip: "Bot de Discord, en español e inglés",
  motion: { pause: "Pausar animaciones", play: "Activar animaciones" },
  slogan: "El servidor está en calma. Casi siempre.",
  tagline: "Compañía, juegos y orden para tu servidor de Discord.",
  news: { label: "Nuevo", text: "Dile a AbbyBot tu cumpleaños, en Discord o en tu perfil.", link: "Ir a mi perfil" },
  add: "Agregar a Discord",
  home: {
    title: "Esta es la casa de AbbyBot",
    text: "Recibe a los nuevos, recuerda los cumpleaños, juega con tu gente y pone orden.",
    featured: "Destacado",
    see: "Ver la función",
    more: "Más cosas que hace",
    all: "Todas las funciones",
  },
  features: {
    title: "Todo lo que sabe hacer",
    text: "Elige una para ver cómo funciona y cómo empezar.",
    filter: "Mostrar",
    every: "Todas",
    groups: { community: "Comunidad", fun: "Diversión", admin: "Administración" },
    details: "Ver detalles",
    about: "Sobre esta función",
    start: "Cómo empezar",
    commands: "Sus comandos",
    related: "También te puede servir",
    next: "Abrir el panel",
  },
  corner: {
    title: "El rincón de AbbyBot",
    lead: "Siempre hay alguien despierto.",
    sub: "Casi siempre es ella.",
    text: "Agrégala a tu servidor, elige qué hace y deja el resto en sus manos.",
  },
  explore: "Explora el sitio",
  members: "Miembros que cuida",
  jokes: { title: "Lo que no sabe hacer", another: "Otra más", list: [
      "Ganar la lotería por ti.",
      "Planear la dominación mundial.",
      "Ganarle a ZUN en Touhou.",
      "Enseñarte a usar la Fuerza.",
      "Que Playboi Carti saque otro álbum.",
      "Revivir a Satoru Gojo.",
      "Vencer a Thanos en un duelo de baile.",
      "Mejorar tu suerte en el gacha.",
      "Encontrar el final secreto de tu vida.",
      "Que los Vengadores te devuelvan la llamada.",
      "Preparar café. El que toma tampoco lo hizo ella.",
      "Ver One Piece completo en un fin de semana.",
    ] },
  community: {
    title: "La gente y el proyecto",
    text: "AbbyBot es un proyecto de código abierto hecho por un equipo pequeño.",
    team: "Quiénes la hacen",
    roles: ["Dirección del proyecto y desarrollo", "Desarrollo", "Arte"],
    follow: "Sigue el proyecto",
    links: { github: "El código fuente", instagram: "Novedades y dibujos", discord: "Nuestro servidor de Discord", mail: "Escríbenos" },
    character: "El personaje",
    story: "AbbyBot interpreta a Abigail «Abby» Monroe, un personaje creado para este proyecto. Tiene paciencia, hasta cierto punto: menciónala demasiadas veces y lo verás.",
  },
  footer: {
    rules: "Reglas",
    policies: "Políticas del bot",
    responsibilities: "Responsabilidades del usuario",
    made: "Un proyecto de",
    rights: "AbbyBotProject. AbbyBot no está afiliada a Discord.",
  },
  commands: {
    title: "Todos los comandos",
    text: "Escribe / en Discord y ella te ayuda a completar el resto.",
    find: "Encuentra un comando",
    search: "Cumpleaños, ban, anime…",
    none: "Ningún comando coincide con «{query}».",
    needs: "Necesita: {permission}",
    optional: "opcional",
    every: "Todos",
    groups: { everyday: "Día a día", fun: "Diversión", moderation: "Moderación", privacy: "Privacidad" },
  },
  status: {
    title: "¿Está despierta?",
    checking: "Revisando…",
    online: "Sí. AbbyBot está en línea",
    offline: "No. AbbyBot está desconectada",
    unknown: "No pudimos averiguarlo",
    text: "Esta página lo revisa sola cada minuto.",
    latency: "Tiempo de respuesta",
    servers: "Servidores",
    members: "Miembros en ellos",
  },
  missing: {
    title: "Esta página no está",
    text: "AbbyBot buscó por todas partes. Puede que la dirección tenga un error, o que sea una página de la web antigua.",
    back: "Volver al inicio",
  },
  feature: {
    welcome: {"title": "Bienvenidas y roles", "text": "Nadie entra sin un saludo.", "about": ["AbbyBot saluda a cada miembro nuevo en el canal que elijas, por mensaje directo o de las dos formas. También puede despedir a quien se va.", "Le da sus roles al llegar. Si tu servidor tiene una pantalla de reglas, espera a que las acepte.", "Si llega una multitud de golpe, la resume en un mensaje en vez de inundar el chat."], "steps": ["Elige un canal en Bienvenida y escribe tu mensaje, o deja el suyo.", "Escoge los roles en Roles automáticos. El rol de AbbyBot debe estar por encima.", "Envíate una prueba antes de guardar."]},
    birthdays: {"title": "Cumpleaños", "text": "Cada persona le cuenta su día; ella hace el resto.", "about": ["Cada persona da su propio cumpleaños, solo el día y el mes. AbbyBot felicita una vez, a la hora que elijas y con el reloj de tu servidor.", "Si no estaba a esa hora, lo hace apenas vuelve ese mismo día. A quienes nacieron el 29 de febrero los felicita el 28 cuando no hay 29."], "steps": ["Activa Cumpleaños y elige el canal, la hora y la zona horaria.", "Dile a tu gente que use /birthday set, o que abra su perfil en el panel."]},
    games: {"title": "Juegos y reacciones", "text": "Una rival que siempre tiene tiempo.", "about": ["Rétala a piedra, papel o tijera, reacciona con un GIF de anime, por tu cuenta o hacia alguien, o aplica un efecto a una imagen.", "Y si alguien necesita ánimo, tiene fotos de gatos y perros."], "steps": ["No hay nada que configurar. Escribe / y elige."]},
    anime: {"title": "Anime y manga", "text": "Zanja la discusión sin salir del chat.", "about": ["Busca un anime, un manga o un personaje: tipo, estado, puntuación, episodios, estudio y géneros, con datos de AniList."], "steps": ["No hay nada que configurar. Escribe /anime y empieza a poner el nombre."]},
    weather: {"title": "Clima", "text": "Con paraguas o sin paraguas.", "about": ["El clima de cualquier ciudad, ahora y en los próximos días, con datos de Open-Meteo."], "steps": ["No hay nada que configurar. Escribe /weather y la ciudad."]},
    moderation: {"title": "Moderación", "text": "Las mismas reglas para todos.", "about": ["Advertencias, aislamientos, expulsiones, baneos y borrado de mensajes. Cada comando es solo para quien ya tiene ese permiso en Discord, y respeta el orden de los roles.", "Las advertencias se acumulan: tú decides desde cuántas hay aislamiento, expulsión o baneo. La persona recibe un mensaje directo con el motivo."], "steps": ["Revisa Moderación en el panel y define las sanciones automáticas.", "Da a AbbyBot los permisos que necesita. El resumen te dice cuáles faltan."]},
    logs: {"title": "Logs", "text": "Lo que pasó mientras no estabas.", "about": ["Cinco logs separados: moderación, miembros, mensajes, servidor y voz. Cada uno con su canal y sus eventos, y los de mensajes y voz pueden ignorar canales.", "El log de mensajes nunca incluye el texto: solo de quién era, dónde y cuándo."], "steps": ["Crea un canal privado para tu equipo.", "Activa en el panel los logs que quieras y envía una prueba."]},
    dashboard: {"title": "El panel", "text": "Todo desde el navegador, sin memorizar nada.", "about": ["Entra con Discord y configura cada servidor que administras. Ves una vista previa de cada mensaje y puedes enviar una prueba real antes de guardar.", "El resumen te avisa de canales borrados y permisos que faltan, y el historial recuerda quién cambió qué."], "steps": ["Agrega a AbbyBot a tu servidor.", "Entra con la cuenta de Discord que lo creó o lo administra."]},
  },
  shots: {
    welcome: [{
      label: "AbbyBot da la bienvenida a Ren, miembro número 128, y Vale saluda.",
      channel: "bienvenida",
      messages: [
        {
          by: "abby",
          at: "12:00",
          text: "@Ren",
          embed: { text: "¡Te damos la bienvenida a **Kessoku Fans**, @Ren! Eres el miembro número 128.", thumb: "ren" },
        },
        { by: "vale", at: "12:01", text: "hola Ren! lo bueno está en #música" },
      ],
    }],
    birthdays: [{
      label: "AbbyBot felicita a Mika por su cumpleaños en el canal general y Leo se suma.",
      channel: "general",
      messages: [
        { by: "abby", at: "09:00", embed: { text: "¡Feliz cumpleaños, @Mika! Que tengas un gran día. 🎂", thumb: "mika" } },
        { by: "leo", at: "09:02", text: "felicidades!! hoy hay torta?" },
        { by: "mika", at: "09:04", text: "se acordaron 😭" },
      ],
    }],
    games: [{
      label: "Leo juega piedra, papel o tijera contra AbbyBot y pierde.",
      channel: "juegos",
      messages: [
        {
          by: "abby",
          at: "17:08",
          used: ["leo", "**Leo** usó **/rockpaperscissors**"],
          text: "Elegiste **Piedra**.\nMmm... yo elijo...\n¡**Papel**!\n¡Perdiste! Elegiste Piedra y yo Papel. Esta vez gané yo.",
        },
        { by: "leo", at: "17:09", text: "al mejor de tres" },
      ],
    }],
    anime: [{
      label: "Vale busca el anime Bocchi the Rock! con AbbyBot.",
      channel: "anime",
      messages: [
        {
          by: "abby",
          at: "17:20",
          used: ["vale", "**Vale** usó **/anime**"],
          embed: {
            title: "Bocchi the Rock!",
            fields: [
              ["Tipo", "Serie de TV"],
              ["Estado", "Terminado"],
              ["Episodios", "12"],
              ["Géneros", "Comedia, Música, Recuentos de la vida"],
            ],
          },
        },
      ],
    }],
    weather: [{
      label: "Ren le pregunta a AbbyBot el clima de Santiago.",
      channel: "general",
      messages: [
        {
          by: "abby",
          at: "08:10",
          used: ["ren", "**Ren** usó **/weather**"],
          embed: {
            title: "Santiago, Chile",
            text: "☀️ **24 °C**, despejado",
            fields: [
              ["Sensación térmica", "23 °C"],
              ["Humedad", "41 %"],
              ["Viento", "11 km/h"],
            ],
          },
        },
      ],
    }],
    moderation: [{
      label: "Mika advierte a un miembro y AbbyBot cuenta tres advertencias.",
      channel: "general",
      messages: [
        {
          by: "abby",
          at: "20:14",
          used: ["mika", "**Mika** usó **/warn**"],
          text: "@Troll recibió una advertencia. Total: **3**.\n@Troll está en aislamiento por 1 hora.",
        },
        { by: "ren", at: "20:15", text: "por fin, paz" },
      ],
    }, {
      label: "El log de moderación muestra quién dio la advertencia y por qué.",
      channel: "log-moderación",
      messages: [
        {
          by: "abby",
          at: "20:14",
          embed: {
            title: "Advertencia a un miembro",
            fields: [
              ["Usuario", "@Troll"],
              ["Moderador", "@Mika"],
              ["Motivo", "Vender entradas en todos los canales"],
              ["Advertencias", "3"],
            ],
          },
        },
      ],
    }],
    logs: [{
      label: "El log de mensajes dice de quién era el mensaje borrado y dónde, sin su texto.",
      channel: "log-mensajes",
      messages: [
        {
          by: "abby",
          at: "18:32",
          embed: {
            title: "Mensaje borrado",
            fields: [
              ["Usuario", "@Leo"],
              ["Canal", "#general"],
              ["Enviado", "Hoy a las 18:31"],
            ],
          },
        },
      ],
    }, {
      label: "El log de moderación muestra quién dio la advertencia y por qué.",
      channel: "log-moderación",
      messages: [
        {
          by: "abby",
          at: "20:14",
          embed: {
            title: "Advertencia a un miembro",
            fields: [
              ["Usuario", "@Troll"],
              ["Moderador", "@Mika"],
              ["Motivo", "Vender entradas en todos los canales"],
              ["Advertencias", "3"],
            ],
          },
        },
      ],
    }],
  },
  dashboard: {
      label: "El panel, con el mensaje de bienvenida en edición junto a su vista previa.",
      server: "Kessoku Fans",
      nav: ["Resumen", "Bienvenida", "Despedida", "Cumpleaños", "Moderación", "Logs", "Historial"],
      title: "Bienvenida",
      text: "Saluda a quienes entran.",
      message: "Mensaje en un canal",
      channelLabel: "Canal",
      channel: "bienvenida",
      messageLabel: "Mensaje",
      template: "¡Hola, {user_mention}! Sírvete algo, que en {server} estás en casa.",
      previewLabel: "Vista previa",
      preview: "¡Hola, @Ren! Sírvete algo, que en Kessoku Fans estás en casa.",
      test: "Enviar prueba",
      pending: "Tienes cambios sin guardar",
      discard: "Descartar",
      save: "Guardar cambios",
    },
};

export const copy: Record<Locale, Copy> = { en, es };
