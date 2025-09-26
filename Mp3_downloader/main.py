#!/usr/bin/env python3
import os
import re
from yt_dlp import YoutubeDL

# Base output folder
OUTPUT_DIR = r"C:\Users\matty\Music\downloads"

# Path to ffmpeg.exe (Windows)
FFMPEG_PATH = r"C:\Users\matty\Music\ffmpeg\bin\ffmpeg.exe"

# Optional: tag MP3 files with ID3 metadata (title/artist/album)
try:
    from mutagen.easyid3 import EasyID3
    from mutagen.id3 import ID3NoHeaderError
    from mutagen.mp3 import MP3
    HAVE_MUTAGEN = True
except Exception:
    HAVE_MUTAGEN = False

def safe_name(s: str) -> str:
    s = re.sub(r'[\\/:*?"<>|]+', ' ', s)   # Windows-illegal chars -> space
    s = re.sub(r'\s{2,}', ' ', s).strip()
    return s

def clean_album_name(s: str | None) -> str:
    """Remove prefixes like 'Album - ', 'Single - ', 'EP - '."""
    if not s:
        return ''
    s = s.strip()
    s = re.sub(r'^(album|single|ep)\s*-\s*', '', s, flags=re.IGNORECASE).strip()
    return s

def _remove_bracketed_with_keywords(text: str, banned: list[str]) -> str:
    """Remove bracketed segments ( () or [] ) that contain any banned keyword.
    Keeps other bracketed parts intact (e.g., Remix) if not matching banned terms.
    """
    if not text:
        return text

    def _drop_if_banned(m: re.Match) -> str:
        inner = m.group(1)
        low = inner.lower()
        return '' if any(k in low for k in banned) else m.group(0)

    # Remove [...] with banned
    text = re.sub(r"\[([^\]]+)\]", _drop_if_banned, text)
    # Remove (...) with banned
    text = re.sub(r"\(([^\)]+)\)", _drop_if_banned, text)
    return text

def _strip_trailing_descriptors(text: str, banned: list[str]) -> str:
    """Remove trailing descriptors like '- Official Video', '| Lyrics', '/ Visualizer' when containing banned keywords."""
    if not text:
        return text
    # Match separators then text; if the right part has a banned keyword, cut it off.
    # Repeat a few times to remove chains.
    for _ in range(3):
        m = re.search(r"\s*([\-|–—|/·•]|\s\|)\s*([^\-–—|/·•]+)$", text)
        if not m:
            break
        right = m.group(2).strip().lower()
        if any(k in right for k in banned):
            text = text[:m.start()].rstrip()
        else:
            break
    return text

def _remove_feat_segments(text: str) -> str:
    if not text:
        return text
    # Remove feat./ft. segments, optionally wrapped in () or []
    pattern = r"\s*(?:\(|\[)?\s*(?:feat\.?|ft\.?)\s+[^\)\]]+(?:\)|\])?"
    return re.sub(pattern, '', text, flags=re.IGNORECASE).strip()

def _drop_artist_from_title(title: str, artist: str | None) -> str:
    """Try to remove artist from a title like 'Artist - Song' or 'Song - Artist'.
    Prefer keeping the side that doesn't look like the artist. Uses en/em dash too.
    """
    if not title:
        return title
    parts = re.split(r"\s[-–—]\s", title)
    if len(parts) == 1:
        return title
    left, right = parts[0].strip(), parts[-1].strip()
    if artist:
        a = artist.lower()
        if a and a in left.lower():
            return right
        if a and a in right.lower():
            return left
    # Heuristic: most YT titles are 'Artist - Song'
    return right

def clean_song_title(info: dict) -> str:
    """Return a cleaned song name without artist or junk like 'Official Video', 'Lyrics', etc.

    Preference order: info.track -> cleaned info.title -> fallback 'audio'.
    """
    banned_keywords = [
        'official', 'lyrics', 'lyric', 'video', 'audio', 'visualizer', 'teaser', 'snippet',
        'hd', 'hq', '4k', 'mv', 'm/v', 'pv', 'promo', 'trailer', 'sped up', 'slowed', 'reverb',
        'tiktok', 'vertical', 'color coded', 'performance', 'live session', 'live', 'radio edit'
    ]

    title = (info.get('track') or info.get('title') or '').strip()
    artist = (info.get('artist') or info.get('uploader') or '').strip()

    if not title:
        return 'audio'

    # If we used info.title, try to drop artist
    title = _drop_artist_from_title(title, artist)
    # Remove feat segments
    title = _remove_feat_segments(title)
    # Remove bracketed junk
    title = _remove_bracketed_with_keywords(title, banned_keywords)
    # Remove trailing descriptors after separators if banned
    title = _strip_trailing_descriptors(title, banned_keywords)
    # Collapse whitespace and dashes at ends
    title = re.sub(r"\s{2,}", ' ', title).strip(" -–—\t\n\r ")
    # If ended up empty, fall back
    return title or 'audio'

def guess_artist(info: dict) -> str:
    """Best-effort contributing artist guess using metadata or uploader.
    Strips trailing ' - Topic' from uploader channels.
    """
    artist = (info.get('artist') or info.get('album_artist') or '').strip()
    if not artist:
        uploader = (info.get('uploader') or info.get('channel') or '').strip()
        if uploader:
            artist = re.sub(r"\s+-\s+Topic$", '', uploader, flags=re.IGNORECASE).strip()
    return artist

def guess_artist_from_title(title: str | None) -> str | None:
    """Guess artist from a title like 'Artist - Track'."""
    if not title:
        return None
    parts = re.split(r"\s[-–—]\s", title.strip(), maxsplit=1)
    if len(parts) == 2:
        cand = parts[0].strip()
        cand = re.sub(r"^[\[(]\s*|\s*[\])]", '', cand).strip()
        if cand and not re.search(r"various\s+artists", cand, re.I):
            return cand
    return None

def compute_album_artist_folder_from_info(info: dict, is_playlist: bool, first_entry: dict | None = None) -> str | None:
    """Compute 'Artist - Album' using best available metadata (prefer first entry)."""
    src = first_entry or info

    artist = guess_artist(src).strip()
    album = (src.get('album') or '').strip()

    # If album missing, try playlist title cleaned from "Album - "
    if not album and is_playlist:
        album = clean_album_name(info.get('title') or '').strip()

    # If album is known but artist is missing, try harder
    if album and not artist:
        # try first entry rich metadata/uploader
        artist = (first_entry and guess_artist(first_entry)) or ''
        if not artist and first_entry:
            artist = guess_artist_from_title(first_entry.get('title') or '') or ''
        if not artist:
            artist = guess_artist(info) or ''
        artist = artist.strip()

    if artist and album:
        return safe_name(f"{artist} - {album}")

    # As a fallback, parse playlist title patterns
    if is_playlist and (pt := (info.get('title') or '').strip()):
        parts = re.split(r"\s[-–—]\s", pt, maxsplit=1)
        if len(parts) == 2:
            left, right = parts[0].strip(), clean_album_name(parts[1].strip())
            if left and right:
                # Avoid "Album - ..." as final name; prefer Artist - Album
                if left.lower() == 'album':
                    a = artist or (first_entry and guess_artist(first_entry)) or guess_artist(info) or (first_entry and guess_artist_from_title(first_entry.get('title') or '')) or ''
                    a = (a or '').strip()
                    return safe_name(f"{a} - {right}") if a else safe_name(right)
                return safe_name(f"{left} - {right}")

    return None

def write_id3_tags(mp3_path: str, info: dict, clean_title: str) -> None:
    """Write ID3 tags: title, contributing artist (TPE1), album (TALB), and album artist (TPE2)."""
    if not HAVE_MUTAGEN:
        return

    artist_meta = (info.get('artist') or '').strip()
    artist_guess = (
        artist_meta
        or guess_artist_from_title(info.get('title') or '')
        or (info.get('uploader') or info.get('channel') or '').strip()
        or None
    )

    album_raw = (info.get('album') or info.get('playlist_title') or '').strip()
    album = clean_album_name(album_raw) if album_raw else None

    try:
        try:
            audio = EasyID3(mp3_path)
        except ID3NoHeaderError:
            base = MP3(mp3_path)
            base.add_tags(ID3=EasyID3)
            audio = EasyID3(mp3_path)

        if clean_title:
            audio['title'] = [clean_title]
        if artist_guess:
            audio['artist'] = [artist_guess]       # Contributing artists (TPE1)
            audio['albumartist'] = [artist_guess]  # Album artist (TPE2 via EasyID3)
        if album:
            audio['album'] = [album]

        audio.save()
    except Exception:
        pass

def pp_rename_hook(d):
    if d.get('status') != 'finished':
        return
    info = d.get('info_dict', {})
    final_path = d.get('filename')
    if not final_path or not final_path.lower().endswith('.mp3'):
        return

    target_dir = os.path.dirname(final_path)

    clean_title = clean_song_title(info)
    base = safe_name(clean_title)
    if not base:
        base = 'audio'
    new_path = os.path.join(target_dir, f"{base}.mp3")

    # Ensure unique filename if already exists
    if os.path.exists(new_path) and os.path.normcase(new_path) != os.path.normcase(final_path):
        i = 1
        while True:
            candidate = os.path.join(target_dir, f"{base} ({i}).mp3")
            if not os.path.exists(candidate):
                new_path = candidate
                break
            i += 1
            if i > 200:
                new_path = final_path  # Give up and keep original
                break

    # Rename if needed
    if os.path.normcase(new_path) != os.path.normcase(final_path):
        try:
            os.replace(final_path, new_path)
        except Exception:
            new_path = final_path

    # Always attempt to tag
    write_id3_tags(new_path, info, clean_title)

def main(url=None, progress_callback=None):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    if url is None:
        url = input("Enter YouTube video or playlist URL: ").strip()

    # Get playlist info to extract playlist title if it's a playlist
    with YoutubeDL({'quiet': True, 'extract_flat': True}) as ydl:
        info = ydl.extract_info(url, download=False)
        is_playlist = 'entries' in info and info.get('_type') == 'playlist'
        playlist_title = safe_name(info.get('title', '')) if is_playlist else None

    # If playlist, fetch full metadata for the first entry to infer artist/album reliably
    first_entry_full = None
    if is_playlist:
        try:
            first = (info.get('entries') or [None])[0] or {}
            first_url = first.get('url') or (f"https://www.youtube.com/watch?v={first.get('id')}" if first.get('id') else None)
            if first_url:
                with YoutubeDL({'quiet': True}) as y2:
                    first_entry_full = y2.extract_info(first_url, download=False)
        except Exception:
            first_entry_full = None

    # Set output directory: prefer 'Artist - Album' if we can infer it
    folder_name = compute_album_artist_folder_from_info(info, is_playlist, first_entry=first_entry_full)
    if folder_name:
        output_dir = os.path.join(OUTPUT_DIR, folder_name)
    elif is_playlist and playlist_title:
        output_dir = os.path.join(OUTPUT_DIR, playlist_title)
    else:
        output_dir = OUTPUT_DIR
    os.makedirs(output_dir, exist_ok=True)

    # Progress tracking
    total_items = len(info.get('entries', [])) if is_playlist else 1
    current_item = [0]

    def progress_hook(d):
        # Called for each download event
        if d.get('status') == 'finished':
            current_item[0] += 1
            if progress_callback:
                percent = int(100 * current_item[0] / total_items)
                progress_callback(percent)

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": {
            "default": "%(title)s.%(ext)s",
        },
        "paths": {"home": output_dir},
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "0",  # best VBR
        }],
        "postprocessor_hooks": [pp_rename_hook],
        "progress_hooks": [progress_hook],

        "ffmpeg_location": FFMPEG_PATH,
        "windowsfilenames": True,    
        "restrictfilenames": False,   
        "yesplaylist": True,
        "ignoreerrors": True,
        "quiet": False,
        "nocheckcertificate": True,
        "download_archive": os.path.join(OUTPUT_DIR, "downloaded.txt"),
    }

    with YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

if __name__ == "__main__":
    main()
