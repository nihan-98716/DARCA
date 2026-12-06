import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export * from "../utils";

export function cn(...inputs) {
  return twMerge(clsx(inputs));
}
