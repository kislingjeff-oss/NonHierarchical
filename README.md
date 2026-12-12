# Meetings without hierarchy

This repository holds a knowledge bundle on how a group can meet without hierarchy. The work starts with the non-Native members of the Decolonial Repair Network (DRN). DRN supports Great Plains Action Society (GPAS).

* **Interface:** `index.html`. It has the same look as Channels Into Knowledge: a dark page, a clay picture and pastel cards that open each part of the bundle. On GitHub Pages: https://kislingjeff-oss.github.io/NonHierarchical/
* **Bundle:** `bundle/`. An OKF v0.2 bundle. Most records are machine-made drafts under `bundle/AI generated/`. The group can change them or set them aside.
* **Source:** the folder `1.0 Non hierarchical/OKF-non-hierarchical` in Jeff Kisling's Google Drive. A scheduled task copies it here each day.

## What the daily copy does

1. It reads `scripts/drive-manifest.json` to find the time of the last copy.
2. It finds the Drive files that changed after that time, and new or removed files.
3. It downloads the changed files.
4. It runs `scripts/publish_filter.py`. This removes private material before anything is made public.
5. It runs `scripts/build_site.py`. This makes `index.html` again from `bundle/`.
6. It makes a commit and pushes it, only if a file changed.

The copy reads Google Drive, not Jeff's computer. The computer can be off. Changes made on the computer arrive when Google Drive for desktop syncs them.

## Private material

`scripts/publish_filter.py` holds the rules. It does not publish:

* the Obsidian settings folder,
* files larger than 20 MB,
* the internal note on an earlier accompaniment program, and any line that names that program.

## Build by hand

```
python3 scripts/publish_filter.py STAGING_DIR bundle
python3 scripts/build_site.py
```

`vendor/` holds marked 4.3 (MIT). `build_site.py` puts it and the clay picture `site/hero.jpg` into `index.html`, so the page is one file.

## Two rules for this work

* Write "active objection" when we speak of refusing harm.
* Do not take Indigenous practices for our own use unless a Native person offers them.

## Media

Files in `media/` show in the "Want to watch or look?" panel. To add one, drag it onto
https://github.com/kislingjeff-oss/NonHierarchical/upload/main/media and select "Commit changes".
The page lists new media files at once; the next build adds them to the built-in list. Keep each file under 100 MB.
