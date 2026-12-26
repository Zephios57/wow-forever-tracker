# Site gratuit Too Old Forever

Cette version statique est destinée à GitHub Pages. Le site public est dans `docs/`. Le roster est actualisé par GitHub Actions toutes les six heures.

## Configuration nécessaire
1. Dans GitHub > Settings > Secrets and variables > Actions, créer les secrets `BLIZZARD_CLIENT_ID` et `BLIZZARD_CLIENT_SECRET`.
2. Dans Settings > Pages, choisir **Deploy from a branch**, branche `site-gratuit`, dossier `/docs`, puis Save.
3. Dans Actions, lancer manuellement **Synchroniser le roster WoW Forever** pour tester la première synchronisation.

Le client secret ne doit jamais être placé dans les fichiers du site ou dans le code JavaScript public.
L'API Forever est non documentée et susceptible d'évoluer. Si Blizzard modifie son endpoint, le script de synchronisation devra être adapté.
