# immich-favorite-albums

Puts the favorites of several [Immich](https://immich.app) accounts together in shared albums, one per year: `Family 2025`,
`Family 2026`, and so on.

Useful when two people each have their own account but want one collection of the best photos. Give a photo a heart, and the
next run puts it in the right album. One Python script, no packages needed. Used with Immich 3.4.
<!-- TODO Thijs: one sentence on how you use it at home, if you want that public. -->

## How it works

```mermaid
flowchart LR
    A[Favorites<br/>account 1] --> S[sync.py<br/>sorts by year taken]
    B[Favorites<br/>account 2] --> S
    S --> Y[Shared albums<br/>one per year]
```

1. It reads the favorites of every account you give an API key for.
2. The first account owns the albums. Missing albums are created and shared with the others as editors.
3. Each account adds its own photos, because Immich does not let you add photos that belong to someone else.

There is no AI in this project: it only uses the Immich API.

## Security and trust

- **It only adds.** It never deletes or changes photos. Removing a heart does not remove the photo from the album, and photos
  you added by hand stay.
- **Limited API keys.** Each key needs only the permissions listed in `config.env.example`. None of them allows deleting.
- **Credentials** are in `config.env`, which is in `.gitignore`.
- **Nothing leaves your network** if Immich runs there: the script only talks to the address in `IMMICH_URL`.

## Quick start

1. In Immich, create an API key for each account under **Account Settings > API Keys**.
2. Create the config, fill it in, and look at what would happen before you run it:

   ```bash
   git clone https://github.com/thijslnl/immich-favorite-albums.git && cd immich-favorite-albums
   cp config.env.example config.env
   chmod 600 config.env
   python3 sync.py --dry-run
   python3 sync.py
   ```

3. Run it daily with cron, for example at 03:30:

   ```
   30 3 * * * python3 /path/to/immich-favorite-albums/sync.py
   ```

Running it again is safe: photos that are already in an album are skipped. The exit code is not zero when something went wrong,
so you can attach a notification to it.

## Limitations

- There are no automated tests; `--dry-run` shows the plan without changing anything.
- An existing album is reused only when the first account owns it and the name matches exactly.
- Someone who is only a viewer of an album cannot add photos. The script warns you; change them to editor in Immich.
- Unofficial, not part of the Immich project.
