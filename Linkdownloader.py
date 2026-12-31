import re
import uuid
import shutil
import asyncio
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, HttpUrl
import yt_dlp


# --- Deteksi Otomatis Lokasi FFmpeg (Pydroid 3 / Termux / PC) ---
def get_ffmpeg_location() -> Optional[str]:
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return None  # yt-dlp akan otomatis memakai ffmpeg sistem

    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


FFMPEG_LOCATION = get_ffmpeg_location()

app = FastAPI(title="Universal Link Downloader", version="1.4.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent
DOWNLOAD_DIR = BASE_DIR / "temp_downloads"
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)


# --- HTML + Tailwind CSS + Vanilla JS ---
HTML_CONTENT = r"""<!DOCTYPE html>
<html lang="id" class="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Universal Link Downloader</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script>
    tailwind.config = {
      darkMode: 'class',
      theme: {
        extend: {
          colors: {
            brand: {
              500: '#6366f1',
              600: '#4f46e5',
              700: '#4338ca',
            }
          }
        }
      }
    }
  </script>
</head>
<body class="bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100 min-h-screen transition-colors duration-300 flex flex-col">

  <!-- Navbar -->
  <header class="border-b border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-900/80 backdrop-blur sticky top-0 z-10">
    <div class="max-w-4xl mx-auto px-4 py-4 flex items-center justify-between">
      <div class="flex items-center gap-2.5">
        <div class="w-9 h-9 rounded-xl bg-brand-600 flex items-center justify-center text-white shadow-lg shadow-brand-500/30">
          <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2.2" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/>
          </svg>
        </div>
        <div>
          <h1 class="text-lg font-bold tracking-tight leading-tight">Universal Downloader</h1>
          <div class="flex items-center gap-1.5 text-[11px] font-medium text-slate-500 dark:text-slate-400">
            <span id="connDot" class="w-2 h-2 rounded-full bg-emerald-500"></span>
            <span id="connText">Terhubung ke Server</span>
          </div>
        </div>
      </div>

      <!-- Toggle Dark Mode -->
      <button id="themeToggle" type="button" aria-label="Toggle Dark Mode"
        class="p-2 rounded-lg bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 transition">
        <svg class="w-5 h-5 hidden dark:block text-amber-400" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" d="M12 3v1m0 16v1m9-9h-1M4 12H3m15.364 6.364l-.707-.707M6.343 6.343l-.707-.707m12.728 0l-.707.707M6.343 17.657l-.707.707M16 12a4 4 0 11-8 0 4 4 0 018 0z"/>
        </svg>
        <svg class="w-5 h-5 block dark:hidden text-slate-700" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z"/>
        </svg>
      </button>
    </div>
  </header>

  <!-- Main Content -->
  <main class="flex-1 max-w-3xl w-full mx-auto px-4 py-12">
    <div class="text-center mb-10">
      <h2 class="text-3xl sm:text-4xl font-extrabold tracking-tight mb-3">
        Unduh Video &amp; Audio <span class="text-brand-500">Tanpa Batas</span>
      </h2>
      <p class="text-slate-600 dark:text-slate-400 max-w-xl mx-auto text-sm sm:text-base">
        Tempel tautan dari YouTube, TikTok (tanpa watermark), Instagram, X/Twitter, Facebook, atau SoundCloud.
      </p>
    </div>

    <!-- Form Input URL -->
    <div class="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 sm:p-6 shadow-sm">
      <form id="fetchForm" class="flex flex-col sm:flex-row gap-3">
        <div class="relative flex-1 flex items-center">
          <input
            type="url"
            id="urlInput"
            placeholder="Tempel tautan video/audio di sini..."
            required
            class="w-full pl-4 pr-20 py-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-700 focus:outline-none focus:ring-2 focus:ring-brand-500 text-sm sm:text-base"
          />
          <button
            type="button"
            id="pasteBtn"
            class="absolute right-2 px-3 py-1.5 text-xs font-semibold rounded-lg bg-slate-200 dark:bg-slate-800 hover:bg-slate-300 dark:hover:bg-slate-700 transition"
          >
            Paste
          </button>
        </div>
        <button
          type="submit"
          id="submitBtn"
          class="px-6 py-3.5 rounded-xl bg-brand-600 hover:bg-brand-700 text-white font-semibold text-sm sm:text-base transition flex items-center justify-center gap-2 disabled:opacity-60 disabled:cursor-not-allowed"
        >
          <span>Proses Link</span>
        </button>
      </form>

      <!-- Status / Error Alert -->
      <div id="statusBox" class="hidden mt-4 p-3.5 rounded-xl text-sm flex items-center gap-2.5"></div>
    </div>

    <!-- Loading Spinner -->
    <div id="loadingBox" class="hidden mt-8 text-center py-8">
      <div class="w-10 h-10 border-4 border-brand-500 border-t-transparent rounded-full animate-spin mx-auto mb-3"></div>
      <p id="loadingText" class="text-sm text-slate-600 dark:text-slate-400 font-medium">Mengambil informasi media...</p>
    </div>

    <!-- Preview Card -->
    <div id="previewCard" class="hidden mt-8 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl overflow-hidden shadow-lg">
      <div class="grid grid-cols-1 sm:grid-cols-5 gap-0">
        <!-- Thumbnail -->
        <div class="sm:col-span-2 bg-slate-200 dark:bg-slate-800 relative aspect-video sm:aspect-auto">
          <img id="mediaThumb" src="" alt="Thumbnail" class="w-full h-full object-cover" />
          <span id="mediaDuration" class="absolute bottom-2 right-2 px-2 py-0.5 text-xs font-semibold rounded bg-black/75 text-white"></span>
        </div>

        <!-- Detail & Pilihan Download -->
        <div class="sm:col-span-3 p-5 flex flex-col justify-between gap-4">
          <div>
            <div class="flex items-center gap-2 mb-2">
              <span id="mediaPlatform" class="px-2.5 py-0.5 text-xs font-semibold rounded-full bg-brand-500/15 text-brand-600 dark:text-brand-400"></span>
              <span id="mediaUploader" class="text-xs text-slate-500 dark:text-slate-400 truncate"></span>
            </div>
            <h3 id="mediaTitle" class="font-bold text-base sm:text-lg leading-snug line-clamp-2"></h3>
          </div>

          <div class="flex flex-col sm:flex-row gap-3 pt-2 border-t border-slate-100 dark:border-slate-800">
            <select id="formatSelect"
              class="flex-1 px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-700 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500">
            </select>
            <button id="downloadBtn" type="button"
              class="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm transition flex items-center justify-center gap-2 disabled:opacity-60">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2.2" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/>
              </svg>
              <span>Unduh</span>
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Fitur Recent & History -->
    <section id="historySection" class="hidden mt-10 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 shadow-sm">
      <div class="flex items-center justify-between mb-4">
        <div class="flex items-center gap-2">
          <button id="tabRecent" type="button"
            class="px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-brand-600 text-white transition">
            Recent
          </button>
          <button id="tabHistory" type="button"
            class="px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700 transition">
            History Unduhan
          </button>
        </div>
        <button id="clearHistoryBtn" type="button"
          class="text-xs font-medium text-red-500 hover:text-red-600 transition">
          Hapus Semua
        </button>
      </div>
      <div id="historyList" class="space-y-3"></div>
    </section>
  </main>

  <footer class="py-6 text-center text-xs text-slate-500">
    Universal Link Downloader • FastAPI + yt-dlp (Auto FFmpeg)
  </footer>

  <script>
    const API_BASE_URL = window.location.origin;

    const themeToggle = document.getElementById("themeToggle");
    const connDot = document.getElementById("connDot");
    const connText = document.getElementById("connText");
    const fetchForm = document.getElementById("fetchForm");
    const urlInput = document.getElementById("urlInput");
    const pasteBtn = document.getElementById("pasteBtn");
    const submitBtn = document.getElementById("submitBtn");
    const statusBox = document.getElementById("statusBox");
    const loadingBox = document.getElementById("loadingBox");
    const loadingText = document.getElementById("loadingText");
    const previewCard = document.getElementById("previewCard");

    const mediaThumb = document.getElementById("mediaThumb");
    const mediaDuration = document.getElementById("mediaDuration");
    const mediaPlatform = document.getElementById("mediaPlatform");
    const mediaUploader = document.getElementById("mediaUploader");
    const mediaTitle = document.getElementById("mediaTitle");
    const formatSelect = document.getElementById("formatSelect");
    const downloadBtn = document.getElementById("downloadBtn");

    const historySection = document.getElementById("historySection");
    const historyList = document.getElementById("historyList");
    const tabRecent = document.getElementById("tabRecent");
    const tabHistory = document.getElementById("tabHistory");
    const clearHistoryBtn = document.getElementById("clearHistoryBtn");

    let currentUrl = "";
    let activeTab = "recent";

    themeToggle.addEventListener("click", () => {
      document.documentElement.classList.toggle("dark");
    });

    async function checkServerStatus() {
      try {
        const res = await fetch(`${API_BASE_URL}/api/health`, { method: "GET" });
        if (res.ok) {
          connDot.className = "w-2 h-2 rounded-full bg-emerald-500";
          connText.textContent = "Terhubung ke Server";
        } else {
          throw new Error();
        }
      } catch {
        connDot.className = "w-2 h-2 rounded-full bg-red-500 animate-pulse";
        connText.textContent = "Menghubungkan ulang...";
      }
    }
    checkServerStatus();
    setInterval(checkServerStatus, 10000);

    pasteBtn.addEventListener("click", async () => {
      try {
        const text = await navigator.clipboard.readText();
        urlInput.value = text.trim();
        urlInput.focus();
      } catch {
        showStatus("Izin clipboard ditolak browser. Silakan tempel manual (Ctrl+V).", "error");
      }
    });

    function showStatus(message, type = "error") {
      statusBox.classList.remove(
        "hidden",
        "bg-red-500/10", "text-red-600", "dark:text-red-400",
        "bg-emerald-500/10", "text-emerald-600", "dark:text-emerald-400"
      );
      if (type === "error") {
        statusBox.classList.add("bg-red-500/10", "text-red-600", "dark:text-red-400");
      } else {
        statusBox.classList.add("bg-emerald-500/10", "text-emerald-600", "dark:text-emerald-400");
      }
      statusBox.textContent = message;
    }

    function hideStatus() {
      statusBox.classList.add("hidden");
    }

    function isValidUrl(value) {
      try {
        const parsed = new URL(value);
        return parsed.protocol === "http:" || parsed.protocol === "https:";
      } catch {
        return false;
      }
    }

    function getStore(key) {
      try {
        return JSON.parse(localStorage.getItem(key)) || [];
      } catch {
        return [];
      }
    }

    function saveToStore(key, item, maxItems = 20) {
      const list = getStore(key).filter(i => i.url !== item.url || i.format !== item.format);
      list.unshift({
        ...item,
        time: new Date().toLocaleString("id-ID", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" })
      });
      localStorage.setItem(key, JSON.stringify(list.slice(0, maxItems)));
      renderHistory();
    }

    function renderHistory() {
      const key = activeTab === "recent" ? "uld_recent" : "uld_history";
      const items = getStore(key);

      if (getStore("uld_recent").length === 0 && getStore("uld_history").length === 0) {
        historySection.classList.add("hidden");
        return;
      }

      historySection.classList.remove("hidden");
      historyList.innerHTML = "";

      if (items.length === 0) {
        historyList.innerHTML = `<p class="text-xs text-slate-500 dark:text-slate-400 text-center py-4">Belum ada data di tab ini.</p>`;
        return;
      }

      items.forEach(item => {
        const el = document.createElement("div");
        el.className = "flex items-center gap-3 p-2.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800";
        el.innerHTML = `
          <img src="${item.thumbnail || 'https://via.placeholder.com/120x68?text=Media'}" alt="thumb"
            class="w-16 h-10 object-cover rounded-lg bg-slate-200 dark:bg-slate-800 shrink-0" />
          <div class="flex-1 min-w-0">
            <p class="text-xs sm:text-sm font-semibold truncate">${item.title}</p>
            <p class="text-[11px] text-slate-500 dark:text-slate-400 truncate">
              ${item.platform || 'Media'} ${item.formatLabel ? '• ' + item.formatLabel : ''} • ${item.time}
            </p>
          </div>
          <button type="button"
            class="px-3 py-1.5 text-xs font-semibold rounded-lg bg-brand-600/15 text-brand-600 dark:text-brand-400 hover:bg-brand-600 hover:text-white transition shrink-0">
            Pakai
          </button>
        `;
        el.querySelector("button").addEventListener("click", () => {
          urlInput.value = item.url;
          fetchForm.dispatchEvent(new Event("submit"));
          window.scrollTo({ top: 0, behavior: "smooth" });
        });
        historyList.appendChild(el);
      });
    }

    tabRecent.addEventListener("click", () => {
      activeTab = "recent";
      tabRecent.className = "px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-brand-600 text-white transition";
      tabHistory.className = "px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700 transition";
      renderHistory();
    });

    tabHistory.addEventListener("click", () => {
      activeTab = "history";
      tabHistory.className = "px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-brand-600 text-white transition";
      tabRecent.className = "px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700 transition";
      renderHistory();
    });

    clearHistoryBtn.addEventListener("click", () => {
      const key = activeTab === "recent" ? "uld_recent" : "uld_history";
      localStorage.removeItem(key);
      renderHistory();
    });

    fetchForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      hideStatus();
      previewCard.classList.add("hidden");

      const url = urlInput.value.trim();
      if (!isValidUrl(url)) {
        showStatus("Masukkan tautan URL yang valid (diawali http:// atau https://).", "error");
        return;
      }

      submitBtn.disabled = true;
      loadingText.textContent = "Mengambil informasi media...";
      loadingBox.classList.remove("hidden");

      try {
        const res = await fetch(`${API_BASE_URL}/api/info`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url })
        });

        const data = await res.json();
        if (!res.ok) {
          throw new Error(data.detail || "Gagal mengambil data dari tautan.");
        }

        currentUrl = url;
        renderPreview(data.data);
      } catch (err) {
        showStatus(
          err.message === "Failed to fetch"
            ? "Tidak dapat terhubung ke server. Pastikan aplikasi sedang berjalan."
            : err.message,
          "error"
        );
      } finally {
        loadingBox.classList.add("hidden");
        submitBtn.disabled = false;
      }
    });

    function renderPreview(info) {
      mediaThumb.src = info.thumbnail || "https://via.placeholder.com/640x360?text=No+Thumbnail";
      mediaDuration.textContent = info.duration || "";
      mediaPlatform.textContent = info.platform || "Media";
      mediaUploader.textContent = info.uploader || "";
      mediaTitle.textContent = info.title || "Untitled Media";

      formatSelect.innerHTML = "";
      (info.options || []).forEach(opt => {
        const optionEl = document.createElement("option");
        optionEl.value = opt.id;
        optionEl.textContent = opt.label;
        formatSelect.appendChild(optionEl);
      });

      saveToStore("uld_recent", {
        url: currentUrl,
        title: info.title || "Untitled Media",
        thumbnail: info.thumbnail || "",
        platform: info.platform || "Media"
      }, 10);

      previewCard.classList.remove("hidden");
    }

    downloadBtn.addEventListener("click", async () => {
      if (!currentUrl) return;
      const formatId = formatSelect.value;
      const selectedText = formatSelect.options[formatSelect.selectedIndex]?.text || formatId;

      downloadBtn.disabled = true;
      showStatus("Memproses & menyiapkan unduhan Anda. Mohon tunggu sebentar...", "success");

      const downloadUrl = `${API_BASE_URL}/api/download?url=${encodeURIComponent(currentUrl)}&format_id=${encodeURIComponent(formatId)}`;

      try {
        const res = await fetch(downloadUrl);
        if (!res.ok) {
          const errData = await res.json().catch(() => ({}));
          throw new Error(errData.detail || "Gagal mengunduh media.");
        }

        const blob = await res.blob();
        const disposition = res.headers.get("Content-Disposition") || "";
        const match = disposition.match(/filename="?([^"]+)"?/);
        const filename = match ? match[1] : (formatId === "mp3" ? "audio.mp3" : "video.mp4");

        const objectUrl = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = objectUrl;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(objectUrl);

        saveToStore("uld_history", {
          url: currentUrl,
          title: mediaTitle.textContent,
          thumbnail: mediaThumb.src,
          platform: mediaPlatform.textContent,
          format: formatId,
          formatLabel: selectedText
        }, 25);

        showStatus("Unduhan selesai dimulai!", "success");
      } catch (err) {
        showStatus(err.message, "error");
      } finally {
        downloadBtn.disabled = false;
      }
    });

    renderHistory();
  </script>
</body>
</html>
"""


# --- Model & Helper Backend ---
class InfoRequest(BaseModel):
    url: HttpUrl


def sanitize_filename(name: str) -> str:
    return re.sub(r'[\\/*?:"<>|]', "", name).strip()[:100] or "media"


def cleanup_file(file_path: Path):
    try:
        if file_path.exists():
            file_path.unlink()
    except Exception as e:
        print(f"[Auto-Cleanup Error] {file_path}: {e}")


def format_duration(seconds: Optional[int]) -> str:
    if not seconds:
        return "Live / Unknown"
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return f"{h:d}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"


def extract_metadata_sync(url: str) -> dict:
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "skip_download": True,
        "nocheckcertificate": True,
        "source_address": "0.0.0.0" ,
          "extractor_args": {
            "tiktok": {"api_hostname": "api16-normal-c-useast1a.tiktokv.com"}
        },
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
        formats = info.get("formats", [])
        available_heights = {
            f.get("height")
            for f in formats
            if f.get("vcodec") != "none" and f.get("height")
        }

        quality_options = []
        for res in [1080, 720, 480, 360]:
            if any(h >= res for h in available_heights) or not available_heights:
                quality_options.append({
                    "id": f"mp4_{res}",
                    "label": f"MP4 {res}p",
                    "type": "video",
                })

        if not quality_options and info.get("vcodec") != "none":
            quality_options.append({
                "id": "mp4_best",
                "label": "MP4 Kualitas Terbaik (No Watermark)",
                "type": "video",
            })

        quality_options.append({
            "id": "mp3",
            "label": "MP3 Audio Only (192kbps)",
            "type": "audio",
        })

        return {
            "title": info.get("title") or "Untitled Media",
            "thumbnail": info.get("thumbnail") or "",
            "duration": format_duration(info.get("duration")),
            "platform": info.get("extractor_key") or "Unknown",
            "uploader": info.get("uploader") or "Unknown",
            "options": quality_options,
        }


def download_media_sync(url: str, format_id: str, job_id: str) -> tuple[Path, str]:
    output_template = str(DOWNLOAD_DIR / f"{job_id}.%(ext)s")
    ydl_opts = {
        "outtmpl": output_template,
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "concurrent_fragment_downloads": 8 ,
       "http_chunk_size": 10485760 ,
        "buffersize":   1024  *  1024 ,
         "nocheckcertificate": True,
          "source_address": "0.0.0.0",
            "extractor_args": {
            "tiktok": {"api_hostname": "api16-normal-c-useast1a.tiktokv.com"}
        },
    }

    if FFMPEG_LOCATION:
        ydl_opts["ffmpeg_location"] = FFMPEG_LOCATION

    if format_id == "mp3":
        ydl_opts.update({
            "format": "bestaudio/best",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }],
        })
        expected_ext = "mp3"
    else:
        height_str = format_id.replace("mp4_", "")
        if height_str.isdigit():
            h = int(height_str)
            ydl_opts["format"] = (
                f"bestvideo[height<={h}][ext=mp4]+bestaudio[ext=m4a]/"
                f"bestvideo[height<={h}]+bestaudio/best[height<={h}]/best"
            )
        else:
            ydl_opts["format"] = "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best"
        ydl_opts["merge_output_format"] = "mp4"
        expected_ext = "mp4"

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        title = sanitize_filename(info.get("title") or "download")

    downloaded_file = DOWNLOAD_DIR / f"{job_id}.{expected_ext}"
    if not downloaded_file.exists():
        matches = list(DOWNLOAD_DIR.glob(f"{job_id}.*"))
        if not matches:
            raise FileNotFoundError("File gagal disimpan oleh sistem.")
        downloaded_file = matches[0]
        expected_ext = downloaded_file.suffix.lstrip(".")

    return downloaded_file, f"{title}.{expected_ext}"


# --- Endpoints ---
@app.get("/", response_class=HTMLResponse)
def serve_frontend():
    return HTML_CONTENT


@app.get("/api/health")
def health_check():
    return {
        "status": "online",
        "ffmpeg_mode": "imageio-ffmpeg" if FFMPEG_LOCATION else ("system" if shutil.which("ffmpeg") else "missing"),
    }


@app.post("/api/info")
async def get_media_info(payload: InfoRequest):
    try:
        metadata = await asyncio.to_thread(extract_metadata_sync, str(payload.url))
        return {"success": True, "data": metadata}
    except yt_dlp.utils.DownloadError as e:
        err_msg = str(e).lower()
        if "private" in err_msg:
            detail = "Media ini bersifat privat dan tidak dapat diakses."
        elif "unsupported" in err_msg:
            detail = "Tautan atau platform ini belum didukung."
        elif "not found" in err_msg or "404" in err_msg:
            detail = "Video/audio tidak ditemukan atau telah dihapus."
        else:
            detail = "Gagal mengambil informasi dari tautan. Pastikan URL valid dan publik."
        raise HTTPException(status_code=400, detail=detail)
    except Exception as e:
        print(f"[Info Error] {e}")
        raise HTTPException(status_code=500, detail="Terjadi kesalahan internal pada server.")


@app.get("/api/download")
async def download_media(
    background_tasks: BackgroundTasks,
    url: str = Query(...),
    format_id: str = Query("mp4_720"),
):
    if not re.match(r"^https?://", url):
        raise HTTPException(status_code=400, detail="Format URL tidak valid.")

    job_id = str(uuid.uuid4())
    try:
        file_path, download_filename = await asyncio.to_thread(
            download_media_sync, url, format_id, job_id
        )
    except yt_dlp.utils.DownloadError as e:
        print(f"[Download Error] {e}")
        raise HTTPException(status_code=400, detail="Gagal mengunduh media. Tautan mungkin dibatasi.")
    except Exception as e:
        print(f"[Server Error] {e}")
        raise HTTPException(status_code=500, detail="Gagal memproses file. Pastikan ffmpeg/imageio-ffmpeg sudah terinstal.")

    background_tasks.add_task(cleanup_file, file_path)
    media_type = "audio/mpeg" if file_path.suffix == ".mp3" else "video/mp4"
    return FileResponse(path=file_path, filename=download_filename, media_type=media_type)


if __name__ == "__main__":
    import uvicorn
    print(f"[INFO] Mode FFmpeg: {'imageio-ffmpeg' if FFMPEG_LOCATION else ('system' if shutil.which('ffmpeg') else 'tidak ditemukan')}")
    uvicorn.run(app, host="127.0.0.1", port=8000, reload=False)
