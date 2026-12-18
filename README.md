# immich-favorite-albums

Puts the favorites (hearted photos) of several [Immich](https://immich.app) accounts together in shared albums, one
per year: `Family 2025`, `Family 2026`, and so on. Useful when two people each have their own account but want one
collection of the best photos.

One Python script that only uses the standard library. Used with Immich 3.4.

## What it does

- Reads the favorites of every account you give an API key for.
- Puts each photo in the album of the year it was taken. The first account owns the albums; missing albums are
  created and shared with the other accounts as editors.
- Lets each account add its own photos, because Immich does not let you add photos that belong to someone else.
- Only adds. Removing a heart does not remove the photo from the album, and photos you added by hand stay.

## Set it up

1. In Immich, create an API key for each account under **Account Settings > API Keys**. The permissions each key
   needs are listed in `config.env.example`.
2. Create the config and fill it in:

   ```bash
   cp config.env.example config.env
   chmod 600 config.env
   ```

3. See what would happen, then run it:

   ```bash
   python3 sync.py --dry-run
   python3 sync.py
   ```

Running it again is safe: photos that are already in an album are skipped.

## Run it daily

With cron, for example every night at 03:30:

```
30 3 * * * python3 /path/to/immich-favorite-albums/sync.py
```

On Unraid, the User Scripts plugin does the same. The script ends with a non-zero exit code when something went
wrong, so you can attach a notification to that.

## Good to know

- An existing album is reused when the first account owns it and the name matches exactly.
- If a member only has viewer rights on an album, the script warns you. Change it to editor in Immich, otherwise that
  member cannot add photos.
- `config.env` holds API keys and is in `.gitignore`.

This is an unofficial script and not part of the Immich project.
