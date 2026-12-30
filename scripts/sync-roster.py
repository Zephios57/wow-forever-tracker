import json, os, urllib.parse, urllib.request, datetime, pathlib, sys

client_id = os.environ["BLIZZARD_CLIENT_ID"].strip()
client_secret = os.environ["BLIZZARD_CLIENT_SECRET"].strip()
token_req = urllib.request.Request(
    "https://oauth.battle.net/token",
    data=urllib.parse.urlencode({"grant_type": "client_credentials"}).encode(),
    headers={"Authorization": "Basic " + __import__("base64").b64encode(f"{client_id}:{client_secret}".encode()).decode(),
             "Content-Type": "application/x-www-form-urlencoded"},
)
def get_json(url, token, optional=False, label=None):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "User-Agent": "TooOldForeverRoster/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        if optional and error.code == 404:
            if label:
                print(f"{label}: HTTP 404 sur {url}", file=sys.stderr)
            return None
        print(f"Erreur API Blizzard HTTP {error.code} sur {url}: {details}", file=sys.stderr)
        if optional:
            if label:
                print(f"{label}: HTTP {error.code} sur {url}: {details}", file=sys.stderr)
            return None
        raise SystemExit(1)

try:
    with urllib.request.urlopen(token_req, timeout=30) as response:
        token_data = json.load(response)
except urllib.error.HTTPError as error:
    details = error.read().decode("utf-8", errors="replace")
    print(f"Erreur OAuth Blizzard HTTP {error.code}: {details}", file=sys.stderr)
    raise SystemExit(1)
token = token_data["access_token"]

# Les membres du roster exposent des identifiants de classe/race ;
# les noms localisés viennent des index statiques Forever.
static_ns = "static-forever-eu"
classes_data = get_json(
    f"https://eu.api.blizzard.com/data/wow/playable-class/index?namespace={static_ns}&locale=fr_FR", token
)
races_data = get_json(
    f"https://eu.api.blizzard.com/data/wow/playable-race/index?namespace={static_ns}&locale=fr_FR", token
)
class_names = {entry.get("id"): entry.get("name") for entry in classes_data.get("classes", [])}
race_names = {entry.get("id"): entry.get("name") for entry in races_data.get("races", [])}
base_url = ("https://eu.api.blizzard.com/data/wow/guild/too-old-forever"
            "?namespace=profile-forever-eu&locale=fr_FR")
guild = get_json(base_url, token)
guild_realm = guild.get("realm") or {}
guild_realm_slug = guild_realm.get("slug")
# Sur certains royaumes Forever, la fiche de guilde renvoie seulement
# l'identifiant du royaume et son lien API, sans fournir directement le slug.
realm_href = (guild_realm.get("key") or {}).get("href")
if realm_href and not guild_realm_slug:
    realm_data = get_json(realm_href, token, optional=True)
    if realm_data:
        guild_realm_slug = realm_data.get("slug")
if not guild_realm_slug and guild_realm.get("id"):
    realm_data = get_json(
        f"https://eu.api.blizzard.com/data/wow/realm/{guild_realm['id']}?namespace=dynamic-forever-eu&locale=fr_FR",
        token, optional=True
    )
    if realm_data:
        guild_realm_slug = realm_data.get("slug")
# Le royaume de la guilde est connu côté jeu sous le nom « Normal ».
# Son identifiant Blizzard Forever peut ne pas être renvoyé dans la fiche de guilde.
if not guild_realm_slug:
    guild_realm_slug = "normal"

roster_url = guild.get("roster", {}).get("href")
if not roster_url:
    print("La fiche de guilde est accessible, mais Blizzard ne fournit pas de lien roster.", file=sys.stderr)
    raise SystemExit(1)
data = get_json(roster_url, token)
members = []
item_quality_cache = {}

for item in data.get("members", []):
    character = item.get("character", item)
    cls = character.get("playable_class") or character.get("character_class") or {}
    race = character.get("playable_race") or character.get("race") or {}

    class_id = cls.get("id") or character.get("class_id")
    try:
        class_id = int(class_id) if class_id is not None else None
    except (TypeError, ValueError):
        class_id = None

    class_name = cls.get("name") or class_names.get(class_id)
    race_name = race.get("name") or race_names.get(race.get("id"))
    rank = item.get("rank")
    name = character.get("name", "Inconnu")
    slug = character.get("slug") or (f"{name}-{character.get('surname')}".lower() if character.get("surname") else None)
    surname = character.get("surname")
    if surname:
        display_name = f"{name} {surname}"
    elif slug:
        # L'identifiant Blizzard contient le nom complet du personnage.
        parts = slug.split("-")
        display_name = name if len(parts) == 1 else name + " " + " ".join(part[:1].upper() + part[1:] for part in parts[1:])
    else:
        display_name = name
    professions = []
    character_href = (character.get("key") or {}).get("href") or character.get("href")
    if character_href:
        professions_url = character_href.split("?")[0].rstrip("/") + "/professions?namespace=profile-forever-eu&locale=fr_FR"
        profession_data = get_json(professions_url, token, optional=True)
        if profession_data:
            for profession in profession_data.get("primaries", []):
                prof = profession.get("profession", {})
                prof_name = prof.get("name")
                # Blizzard expose généralement les points par palier dans tiers[],
                # et non directement sur l'objet profession.
                tiers = profession.get("tiers") or []
                skill = sum(int(t.get("skill_points") or 0) for t in tiers)
                maximum = sum(int(t.get("max_skill_points") or 0) for t in tiers)
                if not tiers:
                    skill = profession.get("skill_points")
                    maximum = profession.get("max_skill_points")
                if prof_name:
                    label = prof_name
                    if skill is not None and maximum is not None and int(maximum) > 0:
                        label += f" ({skill}/{maximum})"
                    professions.append(label)

    portrait = None

    if slug:
        media_url = (f"https://eu.api.blizzard.com/profile/wow/character/{urllib.parse.quote(slug)}/character-media"
                     "?namespace=profile-forever-eu&locale=fr_FR")
        media = get_json(media_url, token, optional=True)
        if media:
            portrait = next((asset.get("value") for asset in media.get("assets", [])
                             if asset.get("key") in ("avatar", "avatar-sd")), None)
            if portrait and not portrait.startswith("http"):
                portrait = "https://" + portrait

    equipment = []
    # WoW Forever n'utilise pas de royaume dans les URLs de personnages.
    # Le lien character.href du roster est de la forme /character/prenom-nom.
    if character_href:
        character_base = character_href.split("?")[0].rstrip("/")
    elif slug:
        character_base = f"https://eu.api.blizzard.com/profile/wow/character/{urllib.parse.quote(slug)}"
    else:
        character_base = None

    if character_base:
        equipment_url = character_base + "/equipment?namespace=profile-forever-eu&locale=fr_FR"
        equipment_data = get_json(equipment_url, token, optional=True, label=f"Équipement {display_name}")
        if equipment_data:
            for equipped in equipment_data.get("equipped_items", []):
                item = equipped.get("item", {})
                slot = equipped.get("slot", {}).get("name") or equipped.get("slot", {}).get("type") or "Équipement"
                media_href = (item.get("media") or {}).get("key", {}).get("href")
                icon = None
                if media_href:
                    media_data = get_json(media_href, token, optional=True)
                    if media_data:
                        icon = next((asset.get("value") for asset in media_data.get("assets", [])
                                     if asset.get("key") == "icon"), None)
                # Certains objets Forever n'exposent pas de lien media dans l'équipement.
                # Interroger directement la ressource média Blizzard comme solution de repli.
                item_id = item.get("id")
                if not icon and item_id:
                    direct_media_url = (f"https://eu.api.blizzard.com/data/wow/media/item/{item_id}"
                                        "?namespace=static-forever-eu&locale=fr_FR")
                    media_data = get_json(direct_media_url, token, optional=True)
                    if media_data:
                        icon = next((asset.get("value") for asset in media_data.get("assets", [])
                                     if asset.get("key") == "icon"), None)
                # L'API d'équipement peut omettre la rareté : la récupérer depuis la fiche statique de l'objet.
                quality_data = item.get("quality") or {}
                quality_name = quality_data.get("name") if isinstance(quality_data, dict) else quality_data
                if not quality_name and item_id:
                    if item_id not in item_quality_cache:
                        detail_url = (f"https://eu.api.blizzard.com/data/wow/item/{item_id}"
                                      "?namespace=static-forever-eu&locale=fr_FR")
                        item_detail = get_json(detail_url, token, optional=True,
                                               label=f"Rareté objet {item_id}")
                        item_quality_cache[item_id] = (item_detail or {}).get("quality", {}).get("name") if item_detail else None
                    quality_name = item_quality_cache[item_id]
                equipment.append({
                    "id": item.get("id"),
                    "slot": slot,
                    "name": item.get("name") or equipped.get("name") or "Objet inconnu",
                    "level": equipped.get("level", {}).get("value") or equipped.get("level"),
                    "quality": quality_name,
                    "icon": icon,
                })

    members.append({
        "name": name,
        "displayName": display_name,
        "armorySlug": slug,
        "level": character.get("level"),
        "className": class_name,
        "raceName": race_name,
        "portrait": portrait,
        "professions": professions,
        "equipment": equipment,
        "rank": rank,
        "rankName": {0: "Maître de guilde", 1: "Officier", 2: "Raider", 3: "Recrue", 4: "Reroll"}.get(rank, f"Rang {rank}" if rank is not None else None),
    })

members.sort(key=lambda p: (-(p["level"] or 0), p["name"].casefold()))
output = {"guild": "Too Old Forever", "region": "eu",
          "updatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
          "members": members}
pathlib.Path("docs/roster.json").write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Roster synchronisé : {len(members)} personnages, {sum(len(p.get('equipment', [])) for p in members)} pièces d’équipement, royaume={guild_realm_slug or 'introuvable'}.")
