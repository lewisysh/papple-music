from __future__ import annotations

import inspect
import json
import os
from pathlib import Path
from typing import Any

from gamdl.api.wrapper import WrapperApi
from gamdl.downloader import AppleMusicBaseDownloader
from gamdl.downloader.enums import DownloadMode, RemuxFormatMusicVideo
from gamdl.interface import (
    ArtistMediaType,
    CoverFormat,
    DrmBackend,
    MusicVideoCodec,
    MusicVideoResolution,
    SongCodec,
    SyncedLyricsFormat,
    UploadedVideoQuality,
)
from pydantic import BaseModel, Field, field_validator

from . import naming

# Uncommon on purpose: 8765, the old default, is taken by apps such as AnkiConnect.
DEFAULT_PORT = 18765

DATA_DIR = Path(
    os.environ.get("GAMDL_WEB_DATA_DIR", Path.home() / ".gamdl-web")
).expanduser()
SETTINGS_PATH = DATA_DIR / "settings.json"

_downloader_defaults = {
    name: param.default
    for name, param in inspect.signature(
        AppleMusicBaseDownloader.__init__
    ).parameters.items()
}
_wrapper_defaults = {
    name: param.default
    for name, param in inspect.signature(WrapperApi.create).parameters.items()
}


def _env(name: str, default: Any) -> Any:
    return os.environ.get(f"GAMDL_WEB_{name}", default)


# Fields validated against gamdl's own enums so a bad value is rejected on save
# instead of failing halfway through a download.
ENUM_FIELDS: dict[str, type] = {
    "synced_lyrics_format": SyncedLyricsFormat,
    "music_video_resolution": MusicVideoResolution,
    "music_video_remux_format": RemuxFormatMusicVideo,
    "uploaded_video_quality": UploadedVideoQuality,
    "cover_format": CoverFormat,
    "download_mode": DownloadMode,
    "drm_backend": DrmBackend,
}
ENUM_LIST_FIELDS: dict[str, type] = {
    "song_codec_priority": SongCodec,
    "music_video_codec_priority": MusicVideoCodec,
}
LOG_LEVELS = ["DEBUG", "INFO", "WARNING", "ERROR"]
OUTPUT_FORMATS = ["original", "flac", "wav", "aiff", "mp3"]
DJ_KEY_NOTATIONS = ["camelot", "musical", "open"]
MP3_BITRATES = ["320k", "256k", "192k", "V0"]


DISC_FOLDER_TEMPLATE = "Disc %discnumber%/%tracknumber% - %title%"
# Earlier defaults for multi-disc albums: ours, and gamdl's in %variable% form.
OLD_MULTI_DISC_TEMPLATES = {"%discnumber%-%tracknumber% - %title%", "%discnumber%-%tracknumber% %title%"}


class Settings(BaseModel):
    # General
    output_path: str = Field(
        default_factory=lambda: _env("OUTPUT_PATH", str(Path.home() / "Music" / "Papple Music"))
    )
    temp_path: str = Field(default_factory=lambda: _env("TEMP_PATH", str(DATA_DIR / "tmp")))
    cookies_path: str = Field(
        default_factory=lambda: _env("COOKIES_PATH", str(DATA_DIR / "cookies.txt"))
    )
    language: str = "en-US"
    log_level: str = "INFO"
    artist_auto_select: str = ""

    # Wrapper
    use_wrapper: bool = Field(
        default_factory=lambda: _env("USE_WRAPPER", "0").lower() in {"1", "true", "yes"}
    )
    wrapper_url: str = Field(default_factory=lambda: _env("WRAPPER_URL", "http://127.0.0.1:8080"))
    wrapper_decrypt_host: str = Field(
        default_factory=lambda: _env(
            "WRAPPER_DECRYPT_HOST", _wrapper_defaults["decrypt_host"]
        )
    )
    wrapper_decrypt_port: int = Field(
        default_factory=lambda: int(
            _env("WRAPPER_DECRYPT_PORT", _wrapper_defaults["decrypt_port"])
        )
    )
    wrapper_container: str = Field(
        default_factory=lambda: _env("WRAPPER_CONTAINER", "wrapper-v2")
    )

    # Songs
    song_codec_priority: list[str] = ["aac-web"]
    # Exact HLS audio group picked in the download sheet, e.g. audio-alac-stereo-96000-24.
    song_variant: str = ""
    synced_lyrics_format: str = "lrc"
    no_synced_lyrics: bool = False
    synced_lyrics_only: bool = False
    use_album_date: bool = False

    # Music videos / post videos
    music_video_resolution: str = "1080p"
    music_video_codec_priority: list[str] = ["h264", "h265"]
    music_video_remux_format: str = "m4v"
    uploaded_video_quality: str = "best"

    # Cover & files
    cover_format: str = "jpg"
    cover_size: int = 1200
    save_cover: bool = False
    save_playlist: bool = False
    overwrite: bool = False

    # Conversion after download
    output_format: str = "original"
    mp3_bitrate: str = "320k"
    keep_original: bool = False
    save_motion_cover: bool = False

    # Download tools
    download_mode: str = _downloader_defaults["download_mode"].value
    ffmpeg_path: str = _downloader_defaults["ffmpeg_path"]
    nm3u8dlre_path: str = _downloader_defaults["nm3u8dlre_path"]

    # DRM
    drm_backend: str = "widevine"
    wvd_path: str = ""
    prd_path: str = ""

    # Templates, written with %variables% (naming.py); gamdl's {fields} work too.
    # Albums, playlists and single songs each get their own top-level folder.
    album_folder_template: str = "Albums/%albumartist%/%album%"
    compilation_folder_template: str = "Albums/Compilations/%album%"
    no_album_folder_template: str = naming.from_legacy(_downloader_defaults["no_album_folder_template"])
    playlist_folder_template: str = naming.from_legacy(_downloader_defaults["playlist_folder_template"])
    single_disc_file_template: str = "%tracknumber% - %title%"
    # A folder per disc: "Disc 1/01 - Title", "Disc 2/01 - Title".
    multi_disc_file_template: str = DISC_FOLDER_TEMPLATE
    no_album_file_template: str = naming.from_legacy(_downloader_defaults["no_album_file_template"])
    playlist_file_template: str = naming.from_legacy(_downloader_defaults["playlist_file_template"])
    date_tag_template: str = _downloader_defaults["date_tag_template"]
    # Songs downloaded from a playlist URL go under this path instead of the
    # album templates (gamdl itself always files them by album). The file name
    # also names the songs of a pasted list.
    use_playlist_track_path: bool = True
    playlist_track_folder_template: str = "Playlists/%playlist%"
    playlist_track_template: str = "%position% - %artist% - %title%"
    single_song_folder: bool = True
    single_song_template: str = "Songs/%artist% - %title%"
    # "Download whole library" leaves out songs an earlier run already dealt
    # with (library_seen.py), so it only handles songs added since.
    library_new_only: bool = False
    # One-time changes already made to saved settings (see _migrate).
    applied_migrations: list[str] = []
    # Key/BPM tags for DJ software (see dj.py for where they come from).
    dj_tags: bool = False
    dj_key_notation: str = "camelot"
    dj_reference_dir: str = ""
    getsongbpm_api_key: str = ""
    exclude_tags: list[str] = []
    truncate: int | None = None

    @field_validator(*ENUM_FIELDS)
    @classmethod
    def _check_enum(cls, value: str, info) -> str:
        ENUM_FIELDS[info.field_name](value)
        return value

    @field_validator(*ENUM_LIST_FIELDS)
    @classmethod
    def _check_enum_list(cls, value: list[str], info) -> list[str]:
        if not value:
            raise ValueError("at least one codec is required")
        for item in value:
            ENUM_LIST_FIELDS[info.field_name](item)
        return value

    @field_validator("artist_auto_select")
    @classmethod
    def _check_artist_auto_select(cls, value: str) -> str:
        if value:
            ArtistMediaType(value)
        return value

    @field_validator("output_format")
    @classmethod
    def _check_output_format(cls, value: str) -> str:
        if value not in OUTPUT_FORMATS:
            raise ValueError(f"must be one of {', '.join(OUTPUT_FORMATS)}")
        return value

    @field_validator("dj_key_notation")
    @classmethod
    def _check_key_notation(cls, value: str) -> str:
        if value not in DJ_KEY_NOTATIONS:
            raise ValueError(f"must be one of {', '.join(DJ_KEY_NOTATIONS)}")
        return value

    @field_validator("mp3_bitrate")
    @classmethod
    def _check_mp3_bitrate(cls, value: str) -> str:
        if value not in MP3_BITRATES:
            raise ValueError(f"must be one of {', '.join(MP3_BITRATES)}")
        return value

    @field_validator("log_level")
    @classmethod
    def _check_log_level(cls, value: str) -> str:
        value = value.upper()
        if value not in LOG_LEVELS:
            raise ValueError(f"must be one of {', '.join(LOG_LEVELS)}")
        return value

    @field_validator("wrapper_url")
    @classmethod
    def _check_wrapper_url(cls, value: str) -> str:
        if not value.startswith(("http://", "https://")):
            raise ValueError("must start with http:// or https://")
        return value.rstrip("/")

    def merged(self, overrides: dict[str, Any]) -> Settings:
        return Settings.model_validate({**self.model_dump(), **overrides})


# Settings a single download job may override from the download form.
JOB_OVERRIDE_FIELDS = {
    "song_codec_priority",
    "song_variant",
    "music_video_codec_priority",
    "format_label",
    "use_wrapper",
    "music_video_resolution",
    "synced_lyrics_only",
    "overwrite",
    "save_cover",
    # Imported lists save into their own folder.
    "single_song_folder",
    "single_song_template",
    "dj_tags",
    "dj_reference_dir",
    "output_format",
}


PATH_TEMPLATE_FIELDS = (
    "album_folder_template",
    "compilation_folder_template",
    "no_album_folder_template",
    "playlist_folder_template",
    "single_disc_file_template",
    "multi_disc_file_template",
    "no_album_file_template",
    "playlist_file_template",
    "playlist_track_folder_template",
    "playlist_track_template",
    "single_song_template",
)


def _migrate(known: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
    known = _migrate_templates(known, data)
    done = list(known.get("applied_migrations") or [])
    if "disc_folders" not in done:
        # 1.3.9: discs get their own folders. Only the old default changes; a
        # template someone wrote stays, and this runs once.
        if known.get("multi_disc_file_template") in OLD_MULTI_DISC_TEMPLATES:
            known["multi_disc_file_template"] = DISC_FOLDER_TEMPLATE
        known["applied_migrations"] = done + ["disc_folders"]
    return known


def _migrate_templates(known: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
    """Settings saved before 1.3: playlist tracks had one path for folder and
    file, and templates used {fields}. Rewrite them with %variables% when every
    field has one, so Settings shows a single style."""
    track = known.get("playlist_track_template")
    if "playlist_track_folder_template" not in data and track and "/" in track:
        known["playlist_track_folder_template"], _, known["playlist_track_template"] = track.rpartition("/")
    for key in PATH_TEMPLATE_FIELDS:
        if isinstance(known.get(key), str):
            known[key] = naming.from_legacy(known[key])
    return known


class SettingsStore:
    def __init__(self, path: Path = SETTINGS_PATH):
        self.path = path
        self._settings = self._load()

    def _load(self) -> Settings:
        if not self.path.exists():
            return Settings()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return Settings()
        known = _migrate({k: v for k, v in data.items() if k in Settings.model_fields}, data)
        try:
            return Settings.model_validate(known)
        except ValueError:
            return Settings()

    def get(self) -> Settings:
        return self._settings

    def update(self, changes: dict[str, Any]) -> Settings:
        changes = {k: v for k, v in changes.items() if k in Settings.model_fields}
        self._settings = self._settings.merged(changes)
        self.save()
        return self._settings

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.path.with_suffix(".tmp")
        tmp_path.write_text(
            json.dumps(self._settings.model_dump(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        tmp_path.replace(self.path)
