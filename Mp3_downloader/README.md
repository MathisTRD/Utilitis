# YouTube Playlist Downloader
A simple Python script to download YouTube playlists as MP3 files with proper metadata.

## Dependencies
Install the required packages using pip:

```bash
pip install yt-dlp eyed3
```

## Additional Requirements
- **FFmpeg**: Download from [https://ffmpeg.org/download.html](https://ffmpeg.org/download.html)
- Update the `ffmpeg_location` path in [`main.py`](main.py) to match your FFmpeg installation

## Configuration
Edit these variables in [`main.py`](main.py):
- `download_folder`: Where to save the downloaded files
- `ffmpeg_location`: Path to your FFmpeg executable

## Usage
1. Update the `download_folder` path in [`main.py`](main.py) to your desired output directory

2. Run the script:
   ```bash
   python main.py
   ```

3. Enter the YouTube playlist URL when prompted



## Features

- MP3 only 
- Downloads entire YouTube playlists as MP3 files in a single folder (192 kbps)
- Files are named as "Artist - Title.mp3"

