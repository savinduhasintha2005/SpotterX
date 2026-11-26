import { Injectable } from "@angular/core";

@Injectable({ providedIn: "root" })
export class AvatarService {
  url(seed: string, style = "notionists"): string {
    const allowed = ["notionists", "lorelei", "adventurer", "bottts"];
    const selected = allowed.includes(style) ? style : "notionists";
    // Artwork is public and deterministic. Load it as an image so a slow
    // provider cannot occupy API workers or the gym's database connections.
    // Only the random seed is sent; names and email addresses stay here.
    return `https://api.dicebear.com/10.x/${selected}/png?seed=${encodeURIComponent(seed)}&size=128&backgroundColor=d8e9c5`;
  }
}
