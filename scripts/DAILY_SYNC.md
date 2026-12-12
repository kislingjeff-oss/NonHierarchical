# Daily copy from Google Drive: steps for the scheduled task

Run these steps in order. Use the Google Drive connector. Do not use Jeff's computer.

1. Clone `kislingjeff-oss/NonHierarchical` (shallow).
2. Read `scripts/drive-manifest.json`. Note `drive_root_folder_id`, `last_sync`, `folders` and `files`.
3. Search Drive for folders: `'<drive_root_folder_id>' in ancestors and mimeType = 'application/vnd.google-apps.folder'`. Follow every `nextPageToken`.
4. Add each new folder to `folders`. Its path is the parent's path plus its title. Skip `.obsidian` and folders under it.
5. Search Drive for files: `'<drive_root_folder_id>' in ancestors and mimeType != 'application/vnd.google-apps.folder'`, with `excludeContentSnippets: true`. Follow every `nextPageToken`.
6. Keep only files whose parent is in `folders`. Skip Google Docs, Sheets and Slides (`application/vnd.google-apps.*`).
7. Make a staging folder: `cp -r bundle /tmp/staging`.
8. For each kept file that is new, or whose `modifiedTime` differs from the manifest, check its size.
9. If the size is 20 MB or less, download it with `download_file_content`. Copy the saved file to `/tmp/staging/<path>`.
10. For each manifest file that Drive no longer lists, delete `/tmp/staging/<path>`.
11. Update `files` and set `last_sync` to the current UTC time. Write the manifest.
12. Run `python3 -I scripts/publish_filter.py /tmp/staging bundle`.
13. Run `python3 -I scripts/build_site.py`.

WARNING: Do not push if the next check finds a match. Report the file names instead.

14. Run `grep -rIil -E 'qscm|social change ministry|north meadow' bundle index.html`. It must print nothing.
15. Run `git status --porcelain -- bundle index.html`. If it prints nothing, stop. Do not make a commit.
16. Make a commit: `Daily copy from Google Drive, YYYY-MM-DD`, with a list of the changed paths.
17. Push to `main`.

If Drive does not answer, stop. Make no commit. Report that the copy will try again tomorrow.

## The claude.ai copy

The claude.ai page (slug `d42be47e-a59f-4502-880a-54851d29281b`) is public. When you publish to it, set `shared_live` to `public` and `artifact_title` to the title that `get_artifact` gives ("Meetings without hierarchy"). If you do not, the publish is refused.

## Media folder

Do not delete or change `media/`. Jeff adds files there through the GitHub upload page. `build_site.py` lists every file in `media/` in the Media panel.
