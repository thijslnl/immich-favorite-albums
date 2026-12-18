#!/usr/bin/env python3
"""Collect the favorites of several Immich accounts in shared yearly albums.

For each account (API key) all favorites are fetched. Every photo goes to the
album of the year it was taken in (localDateTime). The first account owns the
albums: it creates missing ones and shares them with the other accounts as
editors. Each account then adds its own photos (Immich only lets you add
photos you own).

Add only: removing a favorite does not remove the photo from the album, and
photos added by hand stay where they are.

Config: config.env next to this file (see config.env.example).
Usage:  sync.py            run for real
        sync.py --dry-run  only show what would happen
Exit codes: 0 ok, 1 error, 2 IMMICH_URL or API_KEYS not set.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
CHUNK = 500


def load_config():
    path = os.path.join(HERE, "config.env")
    cfg = {}
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    cfg[k.strip()] = v.strip().strip('"').strip("'")
    except FileNotFoundError:
        sys.exit(f"config not found: {path}")
    keys = [k.strip() for k in cfg.get("API_KEYS", "").split(",") if k.strip()]
    if not cfg.get("IMMICH_URL") or len(keys) < 1:
        print("IMMICH_URL and API_KEYS are required in config.env", file=sys.stderr)
        sys.exit(2)
    return {
        "url": cfg["IMMICH_URL"].rstrip("/") + "/api",
        "keys": keys,
        "name": cfg.get("ALBUM_NAME", "Family {year}"),
        "min_year": int(cfg.get("MIN_YEAR", "0") or 0),
        "include_archived": cfg.get("INCLUDE_ARCHIVED", "false").lower() == "true",
    }


class Immich:
    def __init__(self, base, key):
        self.base, self.key = base, key

    def call(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("x-api-key", self.key)
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:300]
            raise RuntimeError(f"{method} {path} -> HTTP {e.code}: {msg}") from None

    def me(self):
        return self.call("GET", "/users/me")

    def favorites(self, visibilities):
        out = []
        for vis in visibilities:
            body = {"isFavorite": True, "visibility": vis, "size": 1000}
            while True:
                res = self.call("POST", "/search/metadata", body)["assets"]
                out.extend(res["items"])
                if res.get("nextCursor"):
                    body = {**body, "cursor": res["nextCursor"]}
                    body.pop("page", None)
                elif res.get("nextPage"):
                    body = {**body, "page": int(res["nextPage"])}
                else:
                    break
        return out

    def albums(self):
        return self.call("GET", "/albums")

    def create_album(self, name, member_ids):
        users = [{"userId": u, "role": "editor"} for u in member_ids]
        return self.call("POST", "/albums", {"albumName": name, "albumUsers": users})

    def add_users(self, album_id, member_ids):
        users = [{"userId": u, "role": "editor"} for u in member_ids]
        return self.call("PUT", f"/albums/{album_id}/users", {"albumUsers": users})

    def add_assets(self, album_id, ids):
        results = []
        for i in range(0, len(ids), CHUNK):
            results += self.call("PUT", f"/albums/{album_id}/assets", {"ids": ids[i:i + CHUNK]})
        return results


def main():
    dry = "--dry-run" in sys.argv
    cfg = load_config()
    vis = ["timeline", "archive"] if cfg["include_archived"] else ["timeline"]
    clients = [Immich(cfg["url"], k) for k in cfg["keys"]]
    errors = 0

    # Who is who
    users = []
    for c in clients:
        u = c.me()
        users.append(u)
    owner, owner_user = clients[0], users[0]
    member_ids = [u["id"] for u in users[1:] if u["id"] != owner_user["id"]]
    print(f"{'[DRY RUN] ' if dry else ''}owner: {owner_user['name']}, "
          f"members: {', '.join(u['name'] for u in users[1:]) or '-'}")

    # Favorites per account, grouped by year
    plan = []  # (client, user, year, [ids])
    years = set()
    for c, u in zip(clients, users):
        by_year = defaultdict(list)
        for a in c.favorites(vis):
            if a.get("ownerId") != u["id"] or a.get("isTrashed"):
                continue
            ts = a.get("localDateTime") or a.get("fileCreatedAt") or ""
            if len(ts) >= 4 and ts[:4].isdigit() and int(ts[:4]) >= cfg["min_year"]:
                by_year[ts[:4]].append(a["id"])
        total = sum(len(v) for v in by_year.values())
        print(f"{u['name']}: {total} favorites in {len(by_year)} year(s)")
        for y, ids in sorted(by_year.items()):
            plan.append((c, u, y, ids))
            years.add(y)

    # Find, create and share the owner's albums
    album_ids = {}
    existing = {}
    for al in owner.albums():
        roles = {au["user"]["id"]: au["role"] for au in al.get("albumUsers", [])}
        if roles.get(owner_user["id"]) == "owner":
            existing.setdefault(al["albumName"], (al["id"], roles))
    for y in sorted(years):
        name = cfg["name"].replace("{year}", y)
        if name in existing:
            aid, roles = existing[name]
            if any(roles.get(m) == "viewer" for m in member_ids):
                print(f"{name}: warning: a member is viewer; change them to editor by hand")
            to_add = [m for m in member_ids if m not in roles]
            if to_add:
                print(f"{name}: adding {len(to_add)} member(s) as editor")
                if not dry:
                    owner.add_users(aid, to_add)
            album_ids[y] = aid
        else:
            print(f"{name}: creating album, shared with {len(member_ids)} member(s)")
            album_ids[y] = None if dry else owner.create_album(name, member_ids)["id"]

    # Each account adds its own photos
    for c, u, y, ids in plan:
        name = cfg["name"].replace("{year}", y)
        if dry:
            print(f"  {u['name']} -> {name}: {len(ids)} favorites (new ones will be added)")
            continue
        try:
            res = c.add_assets(album_ids[y], ids)
        except RuntimeError as e:
            errors += 1
            print(f"ERROR {u['name']} -> {name}: {e}", file=sys.stderr)
            continue
        added = sum(1 for r in res if r.get("success"))
        dup = sum(1 for r in res if r.get("error") == "duplicate")
        bad = [r for r in res if not r.get("success") and r.get("error") != "duplicate"]
        if added or bad:
            print(f"  {u['name']} -> {name}: +{added} new, {dup} already there"
                  + (f", {len(bad)} failed ({bad[0].get('error')})" if bad else ""))
        if bad:
            errors += 1
    print("done" + (" with errors" if errors else ""))
    return 1 if errors else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
