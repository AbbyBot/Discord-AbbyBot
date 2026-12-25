import { createContext, type ReactNode, useContext, useEffect, useState } from "react";

import type { Locale } from "./api";

const en = {
  "login.title": "Set up AbbyBot for your server",
  "login.text":
    "Welcome messages, automatic roles and server logs, all in one place. Sign in with the Discord account that manages the server.",
  "login.button": "Continue with Discord",
  "login.invite": "Add AbbyBot to a server",
  "login.scopes": "AbbyBot only sees your username and the list of servers you are in.",
  "nav.servers": "Servers",
  "nav.logout": "Log out",
  "nav.language": "Panel language",
  "servers.title": "Your servers",
  "servers.text": "Servers where you are the owner or an administrator.",
  "servers.configure": "Configure",
  "servers.add": "Add AbbyBot",
  "servers.empty": "You do not administer any server with this account.",
  "servers.refresh": "Just added AbbyBot? Reload the page to see the server here.",
  "section.general": "General",
  "section.welcome": "Welcome",
  "section.goodbye": "Goodbye",
  "section.autorole": "Automatic roles",
  "section.logs": "Logs",
  "general.text": "How AbbyBot behaves in this server.",
  "general.locale": "AbbyBot's language",
  "general.locale_hint": "Used for her replies, default messages and logs.",
  "general.reactions": "AbbyBot's reactions",
  "general.reactions_hint":
    "She answers when someone mentions her, and sometimes comments on a deleted message.",
  "welcome.text": "Greet people when they join.",
  "welcome.channel_message": "Message in a channel",
  "welcome.dm": "Direct message",
  "welcome.dm_hint": "Sent privately. Members who block direct messages will not get it.",
  "goodbye.text": "Say something when a member leaves.",
  "message.channel": "Channel",
  "message.text": "Message",
  "message.embed": "Show it in a card with the member's picture",
  "message.default_hint": "Leave it empty to use AbbyBot's own message.",
  "message.insert": "Insert",
  "message.preview": "Preview",
  "placeholder.user_mention": "mention",
  "placeholder.user_name": "name",
  "placeholder.server": "server",
  "placeholder.member_count": "member count",
  "preview.member": "New member",
  "autorole.text": "Roles that new members receive when they join.",
  "autorole.enable": "Give roles to new members",
  "autorole.enable_hint": "If the server has a rules screening, roles are given after accepting it.",
  "autorole.roles": "Roles",
  "autorole.limit": "Up to {max} roles.",
  "autorole.blocked": "AbbyBot cannot give this role: it is above her own role or managed by an app.",
  "autorole.disabled_hint":
    "Greyed-out roles are above AbbyBot's own role or managed by an app, so she cannot give them.",
  "autorole.none": "This server has no roles yet.",
  "logs.text":
    "Choose where each kind of event is recorded. Members who opted out of AbbyBot only appear in the moderation log.",
  "logs.ignored": "Ignored channels",
  "logs.ignored_add": "Add a channel or category…",
  "logs.moderation": "Moderation",
  "logs.moderation_hint": "Who did it and why.",
  "logs.members": "Members",
  "logs.members_hint": "Joins, departures and profile changes.",
  "logs.messages": "Messages",
  "logs.messages_hint": "Author, channel and time. Never the text of the message.",
  "logs.server": "Server",
  "logs.server_hint": "Changes made to the server itself.",
  "logs.voice": "Voice",
  "logs.voice_hint": "Who uses the voice channels.",
  "event.moderation.ban": "Bans",
  "event.moderation.unban": "Unbans",
  "event.moderation.kick": "Kicks",
  "event.moderation.timeout": "Timeouts",
  "event.members.join": "Joins",
  "event.members.leave": "Departures",
  "event.members.nickname": "Nicknames",
  "event.members.roles": "Role changes",
  "event.members.boost": "Boosts",
  "event.messages.edit": "Edited",
  "event.messages.delete": "Deleted",
  "event.messages.bulk_delete": "Bulk deleted",
  "event.server.channels": "Channels",
  "event.server.roles": "Roles",
  "event.server.emojis": "Emojis and stickers",
  "event.server.invites": "Invites",
  "event.server.settings": "Server settings",
  "event.voice.join": "Joins",
  "event.voice.leave": "Departures",
  "event.voice.move": "Moves",
  "channel.choose": "Choose a channel…",
  "channel.gone": "Deleted channel",
  "channel.not_writable": "AbbyBot cannot write in this channel. Check its permissions in Discord.",
  "channel.uncategorized": "No category",
  "missing.view_audit_log":
    "AbbyBot does not have the View Audit Log permission, so moderation and server logs will stay empty.",
  "missing.manage_roles":
    "AbbyBot does not have the Manage Roles permission, so she cannot give roles to new members.",
  "save.dirty": "You have unsaved changes",
  "save.discard": "Discard",
  "save.button": "Save changes",
  "save.saving": "Saving…",
  "save.done": "Changes saved",
  "save.leave": "You have unsaved changes. Leave without saving?",
  "common.loading": "Loading…",
  "common.retry": "Try again",
  "common.remove": "Remove {name}",
  "error.network": "Could not reach the panel. Check your connection and try again.",
  "error.unexpected": "Something went wrong. Try again in a moment.",
  "error.login_required": "Your session ended. Sign in again.",
  "error.login_cancelled": "Sign-in was cancelled.",
  "error.login_failed": "Discord sign-in did not complete. Try again.",
  "error.discord_unavailable": "Discord is not responding right now. Try again in a moment.",
  "error.guild_not_found": "You cannot configure this server with this account.",
  "error.bot_not_in_guild": "AbbyBot is not in this server.",
  "error.unknown_channel": "One of the chosen channels no longer exists. Pick another one.",
  "error.channel_required": "Choose a channel before turning this on.",
  "error.roles_required": "Choose at least one role before turning this on.",
  "error.role_not_assignable": "AbbyBot cannot give one of the chosen roles. Remove it and save again.",
  "error.invalid_data": "Some values are not valid. Review them and save again.",
};

export type Key = keyof typeof en;

const es: Record<Key, string> = {
  "login.title": "Configura AbbyBot en tu servidor",
  "login.text":
    "Mensajes de bienvenida, roles automáticos y logs del servidor en un solo lugar. Entra con la cuenta de Discord que administra el servidor.",
  "login.button": "Continuar con Discord",
  "login.invite": "Agregar AbbyBot a un servidor",
  "login.scopes": "AbbyBot solo ve tu nombre de usuario y la lista de servidores en los que estás.",
  "nav.servers": "Servidores",
  "nav.logout": "Cerrar sesión",
  "nav.language": "Idioma del panel",
  "servers.title": "Tus servidores",
  "servers.text": "Servidores donde eres propietario o administrador.",
  "servers.configure": "Configurar",
  "servers.add": "Agregar AbbyBot",
  "servers.empty": "No administras ningún servidor con esta cuenta.",
  "servers.refresh": "¿Acabas de agregar AbbyBot? Recarga la página para ver el servidor aquí.",
  "section.general": "General",
  "section.welcome": "Bienvenida",
  "section.goodbye": "Despedida",
  "section.autorole": "Roles automáticos",
  "section.logs": "Logs",
  "general.text": "Cómo se comporta AbbyBot en este servidor.",
  "general.locale": "Idioma de AbbyBot",
  "general.locale_hint": "Se usa en sus respuestas, los mensajes predeterminados y los logs.",
  "general.reactions": "Reacciones de AbbyBot",
  "general.reactions_hint":
    "Responde cuando alguien la menciona y a veces comenta un mensaje borrado.",
  "welcome.text": "Saluda a quienes entran al servidor.",
  "welcome.channel_message": "Mensaje en un canal",
  "welcome.dm": "Mensaje directo",
  "welcome.dm_hint": "Se envía en privado. No llega a quienes bloquean los mensajes directos.",
  "goodbye.text": "Di algo cuando un miembro se va.",
  "message.channel": "Canal",
  "message.text": "Mensaje",
  "message.embed": "Mostrarlo en una tarjeta con la foto del miembro",
  "message.default_hint": "Déjalo vacío para usar el mensaje propio de AbbyBot.",
  "message.insert": "Insertar",
  "message.preview": "Vista previa",
  "placeholder.user_mention": "mención",
  "placeholder.user_name": "nombre",
  "placeholder.server": "servidor",
  "placeholder.member_count": "n.º de miembros",
  "preview.member": "Nuevo miembro",
  "autorole.text": "Roles que reciben los nuevos miembros al entrar.",
  "autorole.enable": "Dar roles a los nuevos miembros",
  "autorole.enable_hint":
    "Si el servidor pide aceptar las reglas, los roles se entregan después de aceptarlas.",
  "autorole.roles": "Roles",
  "autorole.limit": "Hasta {max} roles.",
  "autorole.blocked":
    "AbbyBot no puede dar este rol: está por encima del suyo o lo gestiona una aplicación.",
  "autorole.disabled_hint":
    "Los roles en gris están por encima del rol de AbbyBot o los gestiona una aplicación, así que no puede darlos.",
  "autorole.none": "Este servidor todavía no tiene roles.",
  "logs.text":
    "Elige dónde se registra cada tipo de evento. Quienes dejaron de participar en AbbyBot solo aparecen en el log de moderación.",
  "logs.ignored": "Canales ignorados",
  "logs.ignored_add": "Agregar un canal o categoría…",
  "logs.moderation": "Moderación",
  "logs.moderation_hint": "Quién lo hizo y por qué.",
  "logs.members": "Miembros",
  "logs.members_hint": "Entradas, salidas y cambios de perfil.",
  "logs.messages": "Mensajes",
  "logs.messages_hint": "Autor, canal y hora. Nunca el texto del mensaje.",
  "logs.server": "Servidor",
  "logs.server_hint": "Cambios hechos al propio servidor.",
  "logs.voice": "Voz",
  "logs.voice_hint": "Quién usa los canales de voz.",
  "event.moderation.ban": "Baneos",
  "event.moderation.unban": "Baneos retirados",
  "event.moderation.kick": "Expulsiones",
  "event.moderation.timeout": "Aislamientos",
  "event.members.join": "Entradas",
  "event.members.leave": "Salidas",
  "event.members.nickname": "Apodos",
  "event.members.roles": "Cambios de roles",
  "event.members.boost": "Mejoras",
  "event.messages.edit": "Editados",
  "event.messages.delete": "Borrados",
  "event.messages.bulk_delete": "Borrado masivo",
  "event.server.channels": "Canales",
  "event.server.roles": "Roles",
  "event.server.emojis": "Emojis y stickers",
  "event.server.invites": "Invitaciones",
  "event.server.settings": "Ajustes del servidor",
  "event.voice.join": "Entradas",
  "event.voice.leave": "Salidas",
  "event.voice.move": "Cambios de canal",
  "channel.choose": "Elige un canal…",
  "channel.gone": "Canal eliminado",
  "channel.not_writable": "AbbyBot no puede escribir en este canal. Revisa sus permisos en Discord.",
  "channel.uncategorized": "Sin categoría",
  "missing.view_audit_log":
    "AbbyBot no tiene el permiso Ver el registro de auditoría, así que los logs de moderación y del servidor quedarán vacíos.",
  "missing.manage_roles":
    "AbbyBot no tiene el permiso Gestionar roles, así que no puede dar roles a los nuevos miembros.",
  "save.dirty": "Tienes cambios sin guardar",
  "save.discard": "Descartar",
  "save.button": "Guardar cambios",
  "save.saving": "Guardando…",
  "save.done": "Cambios guardados",
  "save.leave": "Tienes cambios sin guardar. ¿Salir sin guardarlos?",
  "common.loading": "Cargando…",
  "common.retry": "Reintentar",
  "common.remove": "Quitar {name}",
  "error.network": "No se pudo contactar con el panel. Revisa tu conexión e inténtalo de nuevo.",
  "error.unexpected": "Algo salió mal. Inténtalo de nuevo en un momento.",
  "error.login_required": "Tu sesión terminó. Vuelve a entrar.",
  "error.login_cancelled": "Se canceló el inicio de sesión.",
  "error.login_failed": "No se completó el inicio de sesión con Discord. Inténtalo de nuevo.",
  "error.discord_unavailable": "Discord no responde en este momento. Inténtalo de nuevo en un rato.",
  "error.guild_not_found": "No puedes configurar este servidor con esta cuenta.",
  "error.bot_not_in_guild": "AbbyBot no está en este servidor.",
  "error.unknown_channel": "Uno de los canales elegidos ya no existe. Elige otro.",
  "error.channel_required": "Elige un canal antes de activar esta opción.",
  "error.roles_required": "Elige al menos un rol antes de activar esta opción.",
  "error.role_not_assignable": "AbbyBot no puede dar uno de los roles elegidos. Quítalo y guarda de nuevo.",
  "error.invalid_data": "Hay valores no válidos. Revísalos y guarda de nuevo.",
};

const tables = { en, es };
const STORAGE_KEY = "abbybot.locale";

type Translate = (key: Key, values?: Record<string, string | number>) => string;

interface I18n {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  t: Translate;
  errorText: (code: string) => string;
}

const I18nContext = createContext<I18n | null>(null);

function initialLocale(): Locale {
  const stored = localStorage.getItem(STORAGE_KEY);
  if (stored === "en" || stored === "es") return stored;
  return navigator.language.toLowerCase().startsWith("es") ? "es" : "en";
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocale] = useState(initialLocale);

  useEffect(() => {
    document.documentElement.lang = locale;
    localStorage.setItem(STORAGE_KEY, locale);
  }, [locale]);

  const t: Translate = (key, values = {}) =>
    tables[locale][key].replace(/\{(\w+)\}/g, (match, name: string) =>
      String(values[name] ?? match),
    );
  const errorText = (code: string) => {
    const key = `error.${code}`;
    return t(key in en ? (key as Key) : "error.unexpected");
  };

  return <I18nContext value={{ locale, setLocale, t, errorText }}>{children}</I18nContext>;
}

export function useI18n(): I18n {
  const value = useContext(I18nContext);
  if (value === null) throw new Error("useI18n needs I18nProvider");
  return value;
}
