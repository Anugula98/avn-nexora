import { FaFacebookF, FaInstagram, FaLinkedinIn, FaPinterestP, FaTelegram, FaThreads, FaWhatsapp, FaXTwitter, FaYoutube } from "react-icons/fa6";
import type { IconType } from "react-icons";
import { icons } from "./icons";

/** The networks' own marks. The general icon set (icons.ts) has none. */
export const WhatsAppIcon = FaWhatsapp;
const socialIcons: Record<string, IconType | undefined> = {
  instagram: FaInstagram, youtube: FaYoutube, facebook: FaFacebookF, linkedin: FaLinkedinIn, x: FaXTwitter,
  pinterest: FaPinterestP, telegram: FaTelegram, threads: FaThreads,
};
export const socialIcon = (kind?: string) => socialIcons[kind ?? ""] ?? icons.external;
