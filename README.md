# Custom iptv-org playlist

Builds one M3U playlist from iptv-org, including only feeds whose feed-level language metadata contains Ukrainian (`ukr`), Russian (`rus`) or Polish (`pol`).

Channels are grouped as `Category | Language`. Channel country is not used as a filter. Feeds with no matching language metadata are excluded rather than guessed.

## Setup

1. Create a new **public** GitHub repository, for example `my-iptv`.
2. Upload `generate.py`, `iptv.m3u`, and `.github/workflows/update.yml` (the workflow file must remain at that exact path).
3. Open **Actions** in the repository and enable workflows if GitHub asks.
4. Run **Update IPTV playlist** once using **Run workflow**. The workflow will generate `iptv.m3u` and commit it.
5. Your playlist URL will be:

   `https://raw.githubusercontent.com/USERNAME/REPOSITORY/main/iptv.m3u`

   Replace `USERNAME` and `REPOSITORY` with your GitHub username and repository name.
6. Add that URL to an Lampa IPTV plugin that accepts external M3U URLs.

The workflow refreshes the playlist daily at 03:17 UTC and can also be run manually from Actions.

## Important limitations

- iptv-org feed language metadata describes the feed; it does not independently verify the audio actually playing.
- The script includes streams only when their `feed` ID matches a feed record with one of the three requested languages. Streams without a matching feed/language record are excluded.
- A channel can appear in multiple category/language groups if the database lists multiple categories or supported feed languages.
- Some stream URLs may be offline, geo-blocked, or require headers. The generator preserves referrer and user-agent hints when present, but cannot guarantee playback.
- This is a playlist of publicly listed streams from iptv-org, not a source of paid premium subscriptions.
