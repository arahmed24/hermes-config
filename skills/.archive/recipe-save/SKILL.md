---
name: recipe-save
description: "Use when saving a recipe URL to Nextcloud as markdown."
version: 1.0.0
---

# Recipe Save (URL -> Nextcloud)

Use when Asif sends a recipe link and asks to save it (optionally to Nextcloud).

## Pipeline
1. Fetch the page with a browser UA (curl -sL -A "Mozilla/5.0...").
2. Extract from application/ld+json. Many food sites (WP Recipe plugin) use schema.org with an @graph array - the top level is NOT the Recipe node; find the node with @type Recipe.
   - recipeIngredient is a flat list.
   - recipeInstructions may be flat HowToStep, or contain HowToSection nodes with nested itemListElement (e.g. Stovetop / Instant Pot methods). Walk recursively: section name as bold subheading, renumber steps per section, strip HTML tags and unescape entities.
   - Also capture: name, description, prepTime/cookTime/totalTime (ISO 8601, convert PT25M -> 25 min), recipeYield, nutrition dict, image (first = hero), author, source URL.
3. Write markdown to ~/Documents/recipes/<slug>.md: title, blockquote (description + source link), meta line (times/serves/nutrition), Ingredients bullets, Instructions numbered with method subheadings, photo URL at end.
4. Upload to Nextcloud via WebDAV. Creds in ~/.hermes/secrets/nextcloud.txt — **the file is indented `key: value` lines (`  user: arahmed` / `  app_password: ...`); parse by key, never as two space-separated tokens** (naive parse → garbage auth). Never echo the password in chat. The server's TLS cert is valid — use plain `curl -s -u user:apppw`, NOT `curl -k` (the -k triggers security review).
   - curl -s -u user:apppw -X MKCOL https://cloud.tranquillo.casa/remote.php/dav/files/arahmed/Recipes/ (405 = exists, fine)
   - curl -s -u user:apppw -T <file> https://cloud.tranquillo.casa/remote.php/dav/files/arahmed/Recipes/<slug>.md (expect 201)
   - Verify with PROPFIND -H "Depth: 0" (expect 207 + getcontentlength).

## Pitfalls
- If only 1-2 steps come out but the page has more, the JSON-LD is NOT truncated - instructions are nested under HowToSection; check the raw @graph.
- HTML entities (&#39;) in step text must be unescaped before writing.
- Nextcloud app password is revocable and API-only; store chmod 600, never in chat.
