// Addresses of images on Discord's CDN.
// https://discord.com/developers/docs/reference#image-formatting

import type { BotProfile, Guild, Role } from "./api";

const CDN = "https://cdn.discordapp.com";

/** Animated images have hashes that start with "a_". */
function image(path: string, hash: string, size: number, animate = false): string {
  const animated = animate && hash.startsWith("a_") ? "&animated=true" : "";
  return `${CDN}/${path}/${hash}.webp?size=${size}${animated}`;
}

export function avatarUrl(user: { id: string; avatar: string | null }, animate = false): string {
  if (user.avatar) return image(`avatars/${user.id}`, user.avatar, 160, animate);
  return `${CDN}/embed/avatars/${Number((BigInt(user.id) >> 22n) % 6n)}.png`;
}

export function botAvatarUrl(bot: BotProfile, guildId: string): string {
  return bot.guild_avatar
    ? image(`guilds/${guildId}/users/${bot.id}/avatars`, bot.guild_avatar, 160)
    : avatarUrl(bot);
}

export function decorationUrl(asset: string, animate: boolean): string {
  return `${CDN}/avatar-decoration-presets/${asset}.png?size=160&passthrough=${animate}`;
}

export const nameplateUrl = (asset: string) => `${CDN}/assets/collectibles/${asset}static.png`;

export const tagBadgeUrl = (guildId: string, badge: string) =>
  `${CDN}/guild-tag-badges/${guildId}/${badge}.png?size=32`;

export const userBannerUrl = (id: string, banner: string) =>
  image(`banners/${id}`, banner, 480, true);

export const guildBannerUrl = (guild: Guild) =>
  guild.banner && image(`banners/${guild.id}`, guild.banner, 480);

export const guildIconUrl = (guild: Guild) =>
  guild.icon && image(`icons/${guild.id}`, guild.icon, 128);

export const roleIconUrl = (role: Role) =>
  role.icon && `${CDN}/role-icons/${role.id}/${role.icon}.png?size=32`;

export const hex = (color: number) => `#${color.toString(16).padStart(6, "0")}`;
