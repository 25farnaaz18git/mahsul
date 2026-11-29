"""
maḥṣūl — ElevenLabs Multilingual Voice AI Service
Handles Speech-to-Text (Scribe v2), Text-to-Speech (Eleven Flash v2.5),
audio validation, Markdown normalization for natural speech, static mascot
narration caching, and per-user rate limiting.
Never exposes ELEVENLABS_API_KEY.
"""
from __future__ import annotations

import hashlib
import io
import logging
import re
import threading
import time
import wave
from pathlib import Path
from typing import Iterator, Optional

import requests

from app.config import settings

logger = logging.getLogger(__name__)

ELEVENLABS_BASE_URL = "https://api.elevenlabs.io/v1"

SUPPORTED_LANGUAGES = {"en", "ar", "hi"}
ALLOWED_AUDIO_EXTENSIONS = {"webm", "wav", "mp3", "ogg", "m4a", "mp4", "flac", "aac"}
ALLOWED_AUDIO_MIMES = {
    "audio/webm",
    "video/webm",
    "audio/wav",
    "audio/x-wav",
    "audio/wave",
    "audio/mpeg",
    "audio/mp3",
    "audio/ogg",
    "audio/mp4",
    "audio/x-m4a",
    "audio/m4a",
    "audio/flac",
    "audio/aac",
    "application/octet-stream",
}

# Lightweight in-memory per-user rate limiter (20 voice requests / 60s)
_RATE_LOCK = threading.Lock()
_USER_REQUEST_TIMESTAMPS: dict[str, list[float]] = {}
VOICE_RATE_LIMIT = 20
VOICE_RATE_WINDOW_SEC = 60.0


class VoiceServiceError(Exception):
    """Structured error from VoiceService mapped cleanly to HTTP responses."""

    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def normalize_language(lang: Optional[str]) -> str:
    """Normalize locale strings (e.g., 'ar-SA', 'hi-IN', 'en-US') to 'ar', 'hi', 'en', or 'auto'."""
    if not lang:
        return "auto"
    low = lang.strip().lower()
    if low in ("auto", "detect"):
        return "auto"
    base = low.split("-")[0].split("_")[0]
    if base in SUPPORTED_LANGUAGES:
        return base
    return "en"


def get_voice_id_for_language(language: str) -> str:
    """Select configured ElevenLabs voice ID for 'ar', 'hi', or 'en'."""
    norm = normalize_language(language)
    mapping = {
        "ar": settings.elevenlabs_voice_id_ar,
        "hi": settings.elevenlabs_voice_id_hi,
        "en": settings.elevenlabs_voice_id_en,
    }
    voice_id = mapping.get(norm) or settings.elevenlabs_voice_id_en
    if not voice_id:
        raise VoiceServiceError(
            "voice_not_configured",
            f"No ElevenLabs voice ID configured for language '{norm}'.",
            503,
        )
    return voice_id


def check_voice_enabled() -> None:
    if not settings.voice_enabled or settings.voice_provider.lower() != "elevenlabs":
        raise VoiceServiceError("voice_disabled", "Voice AI is currently disabled.", 503)
    if not settings.elevenlabs_api_key:
        raise VoiceServiceError("voice_not_configured", "ElevenLabs API key is not configured.", 503)


def check_rate_limit(user_id: str) -> None:
    """Enforce per-user request limit to protect ElevenLabs credits."""
    now = time.monotonic()
    with _RATE_LOCK:
        stamps = [t for t in _USER_REQUEST_TIMESTAMPS.get(user_id, []) if now - t < VOICE_RATE_WINDOW_SEC]
        if len(stamps) >= VOICE_RATE_LIMIT:
            raise VoiceServiceError(
                "rate_limit_exceeded",
                "Too many voice requests. Please wait a moment before trying again.",
                429,
            )
        stamps.append(now)
        _USER_REQUEST_TIMESTAMPS[user_id] = stamps


def validate_audio_upload(
    audio_bytes: bytes,
    filename: str = "recording.webm",
    mime_type: Optional[str] = None,
    duration_sec: Optional[float] = None,
) -> tuple[str, str]:
    """Validate audio size, format, and duration (approx 60s limit)."""
    if not audio_bytes or len(audio_bytes) < 100:
        raise VoiceServiceError("invalid_audio", "Audio recording is empty or too short.", 400)

    max_bytes = settings.max_audio_upload_mb * 1024 * 1024
    if len(audio_bytes) > max_bytes:
        raise VoiceServiceError(
            "audio_too_large",
            f"Audio exceeds maximum allowed size of {settings.max_audio_upload_mb} MB.",
            413,
        )

    ext = Path(filename).suffix.lower().lstrip(".")
    clean_mime = (mime_type or "").split(";")[0].strip().lower()
    if ext and ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise VoiceServiceError(
            "unsupported_audio_format",
            f"Unsupported audio extension '.{ext}'. Allowed: {', '.join(sorted(ALLOWED_AUDIO_EXTENSIONS))}.",
            400,
        )
    if clean_mime and clean_mime not in ALLOWED_AUDIO_MIMES and not clean_mime.startswith("audio/"):
        raise VoiceServiceError(
            "unsupported_audio_format",
            f"Unsupported audio MIME type '{clean_mime}'.",
            400,
        )

    # Exact duration check for WAV files
    if ext == "wav" or clean_mime in ("audio/wav", "audio/x-wav", "audio/wave"):
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                if rate > 0:
                    wav_duration = frames / float(rate)
                    if wav_duration > settings.max_audio_duration_sec:
                        raise VoiceServiceError(
                            "audio_too_long",
                            f"Recording duration ({wav_duration:.1f}s) exceeds {settings.max_audio_duration_sec}s limit.",
                            400,
                        )
        except VoiceServiceError:
            raise
        except Exception:
            raise VoiceServiceError("invalid_audio", "Corrupt or unreadable WAV audio.", 400)

    if duration_sec is not None and duration_sec > settings.max_audio_duration_sec:
        raise VoiceServiceError(
            "audio_too_long",
            f"Recording duration ({duration_sec:.1f}s) exceeds {settings.max_audio_duration_sec}s limit.",
            400,
        )

    safe_name = filename if ext in ALLOWED_AUDIO_EXTENSIONS else "recording.webm"
    safe_mime = clean_mime or "audio/webm"
    return safe_name, safe_mime


def prepare_text_for_speech(text: str) -> str:
    """
    Strip Markdown syntax so TTS sounds natural while preserving agricultural
    measurements, numbers, units (pH, mS/cm, °C, L/kg), currencies, and terms.
    """
    cleaned = text.strip()
    # Convert markdown links [label](url) -> label
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    # Remove code fences & inline backticks
    cleaned = re.sub(r"```[\s\S]*?```", " ", cleaned)
    cleaned = cleaned.replace("`", "")
    # Remove headings (#, ##, ###) and bold/italic markers
    cleaned = re.sub(r"(?m)^\s{0,3}#{1,6}\s+", "", cleaned)
    cleaned = re.sub(r"(\*\*|__)(.*?)\1", r"\2", cleaned)
    cleaned = re.sub(r"(\*|_)(.*?)\1", r"\2", cleaned)
    # Convert bullet list prefixes to natural pauses
    cleaned = re.sub(r"(?m)^\s*[-*+]\s+", "", cleaned)
    # Collapse markdown table pipes into commas
    cleaned = re.sub(r"\s*\|\s*", ", ", cleaned)
    # Collapse excessive whitespace
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _extract_elevenlabs_detail(resp: requests.Response) -> tuple[str, str]:
    try:
        err_json = resp.json()
        detail_obj = err_json.get("detail")
        if isinstance(detail_obj, dict):
            return str(detail_obj.get("code") or ""), str(detail_obj.get("message") or "")
        return "", str(detail_obj or "")
    except Exception:
        return "", resp.text[:200]


def _handle_elevenlabs_http_error(resp: requests.Response, action: str) -> None:
    err_code, detail = _extract_elevenlabs_detail(resp)
    if resp.status_code == 401:
        if err_code == "unauthorized" and "missing_permissions" in resp.text:
            raise VoiceServiceError(
                "provider_missing_permissions",
                f"ElevenLabs API key lacks required permission for {action}: {detail}",
                502,
            )
        raise VoiceServiceError("provider_auth_error", "ElevenLabs authentication failed.", 502)
    if resp.status_code == 402:
        raise VoiceServiceError(
            "paid_plan_required",
            detail or "Selected ElevenLabs voice requires a paid plan. Text chat remains available.",
            402,
        )
    if resp.status_code == 429:
        raise VoiceServiceError(
            "quota_exceeded",
            "ElevenLabs voice quota or rate limit reached. Text chat remains available.",
            429,
        )
    if resp.status_code in (400, 422):
        raise VoiceServiceError("invalid_request", f"ElevenLabs {action} rejected input: {detail}", 400)
    raise VoiceServiceError("provider_error", f"ElevenLabs {action} error ({resp.status_code}): {detail}", 502)


def _post_with_retry(url: str, *, action: str, max_attempts: int = 2, **kwargs) -> requests.Response:
    """POST to ElevenLabs with 1 retry on transient network timeout or 502/503/504."""
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            resp = requests.post(url, **kwargs)
            if resp.status_code in (502, 503, 504) and attempt < max_attempts:
                time.sleep(0.5)
                continue
            return resp
        except requests.Timeout as exc:
            last_exc = exc
            if attempt < max_attempts:
                time.sleep(0.5)
                continue
            raise VoiceServiceError("provider_timeout", f"ElevenLabs {action} timed out.", 504)
        except requests.RequestException as exc:
            last_exc = exc
            if attempt < max_attempts:
                time.sleep(0.5)
                continue
            logger.error("ElevenLabs %s request error: %s", action, exc)
            raise VoiceServiceError("provider_unavailable", f"ElevenLabs {action} service unreachable.", 503)
    raise VoiceServiceError("provider_unavailable", f"ElevenLabs {action} failed: {last_exc}", 503)


def transcribe_with_elevenlabs(
    audio_bytes: bytes,
    filename: str = "recording.webm",
    mime_type: Optional[str] = None,
    requested_language: Optional[str] = "auto",
    duration_sec: Optional[float] = None,
) -> dict:
    """Transcribe audio using ElevenLabs Scribe without permanently storing raw audio."""
    check_voice_enabled()
    safe_name, safe_mime = validate_audio_upload(audio_bytes, filename, mime_type, duration_sec)
    norm_req_lang = normalize_language(requested_language)

    data = {"model_id": settings.elevenlabs_stt_model}
    if norm_req_lang != "auto":
        data["language_code"] = norm_req_lang

    resp = _post_with_retry(
        f"{ELEVENLABS_BASE_URL}/speech-to-text",
        action="transcription",
        headers={"xi-api-key": settings.elevenlabs_api_key},
        data=data,
        files={"file": (safe_name, audio_bytes, safe_mime)},
        timeout=30,
    )

    if not resp.ok:
        _handle_elevenlabs_http_error(resp, "transcription")

    payload = resp.json()
    text = (payload.get("text") or "").strip()
    detected_lang = payload.get("language_code") or (None if norm_req_lang == "auto" else norm_req_lang)
    lang_prob = payload.get("language_probability")

    return {
        "text": text,
        "transcript": text,
        "detected_language": detected_lang,
        "requested_language": norm_req_lang,
        "confidence": round(float(lang_prob), 4) if lang_prob is not None else None,
        "status": "completed",
        "provider": "elevenlabs",
        "model_id": settings.elevenlabs_stt_model,
    }


def _cache_dir() -> Path:
    d = settings.upload_path / "voice_cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def synthesize_speech(
    text: str,
    language: str = "en",
    stream: bool = False,
    cacheable: bool = False,
) -> tuple[bytes | Iterator[bytes], dict]:
    """
    Generate MP3 speech audio from text using ElevenLabs TTS (Flash v2.5).
    Reuses cached MP3s for static/mascot narration when cacheable=True.
    """
    check_voice_enabled()
    clean_text = prepare_text_for_speech(text)
    if not clean_text:
        raise VoiceServiceError("empty_text", "Text to synthesize cannot be empty.", 400)
    if len(clean_text) > settings.max_tts_chars:
        raise VoiceServiceError(
            "text_too_long",
            f"Text length ({len(clean_text)}) exceeds {settings.max_tts_chars} character limit.",
            400,
        )

    norm_lang = normalize_language(language)
    if norm_lang == "auto":
        norm_lang = "en"
    voice_id = get_voice_id_for_language(norm_lang)
    model_id = settings.elevenlabs_tts_model

    cache_key = hashlib.sha256(f"{voice_id}|{model_id}|{norm_lang}|{clean_text}".encode("utf-8")).hexdigest()
    cache_file = _cache_dir() / f"{cache_key}.mp3"

    meta = {
        "voice_id": voice_id,
        "language": norm_lang,
        "model_id": model_id,
        "cached": False,
        "clean_text_chars": len(clean_text),
    }

    if cacheable and cache_file.exists():
        meta["cached"] = True
        return cache_file.read_bytes(), meta

    url = f"{ELEVENLABS_BASE_URL}/text-to-speech/{voice_id}/stream" if stream else f"{ELEVENLABS_BASE_URL}/text-to-speech/{voice_id}"
    payload = {
        "text": clean_text,
        "model_id": model_id,
        "language_code": norm_lang,
        "voice_settings": {
            "stability": 0.55,
            "similarity_boost": 0.75,
        },
    }

    resp = _post_with_retry(
        url,
        action="synthesis",
        headers={
            "xi-api-key": settings.elevenlabs_api_key,
            "Accept": "audio/mpeg",
            "Content-Type": "application/json",
        },
        params={"output_format": "mp3_44100_128"},
        json=payload,
        stream=stream,
        timeout=30,
    )

    if not resp.ok:
        _handle_elevenlabs_http_error(resp, "synthesis")

    if stream:
        def _iter_chunks() -> Iterator[bytes]:
            for chunk in resp.iter_content(chunk_size=4096):
                if chunk:
                    yield chunk
        return _iter_chunks(), meta

    audio_bytes = resp.content
    if cacheable and audio_bytes:
        try:
            cache_file.write_bytes(audio_bytes)
        except Exception as exc:
            logger.warning("Failed to write TTS cache %s: %s", cache_file, exc)

    return audio_bytes, meta


# Approved static farmer mascot tour scripts (cached on first synthesis to conserve credits)
MASCOT_SCRIPTS: dict[str, dict[str, str]] = {
    "welcome": {
        "en": "Welcome to Mahsul! I am your farm guide. Use the controls on your screen whenever you are ready to explore.",
        "ar": "مرحباً بك في محصول! أنا مرشدك الزراعي. استخدم الأزرار الظاهرة على شاشتك في أي وقت لاستكشاف المنصة.",
        "hi": "महसूल में आपका स्वागत है! मैं आपका कृषि मार्गदर्शक हूँ। जब भी आप तैयार हों, स्क्रीन पर दिए गए बटन का उपयोग करें।",
    },
    "dashboard_overview": {
        "en": "This dashboard brings together your farm health score, active alerts, water balance, and regional Saudi climate context in one view.",
        "ar": "تجمع لوحة التحكم هذه مؤشر صحة المزرعة والتنبيهات النشطة وتوازن المياه والسياق المناخي في مكان واحد.",
        "hi": "यह डैशबोर्ड आपके फार्म का स्वास्थ्य स्कोर, सक्रिय अलर्ट, जल संतुलन और क्षेत्रीय जलवायु जानकारी एक साथ दिखाता है।",
    },
    "farm_onboarding": {
        "en": "Start by adding your farm location, cultivation method such as hydroponics or aeroponics, reservoir capacity, and water source.",
        "ar": "ابدأ بإضافة موقع مزرعتك ونظام الزراعة المائية أو الهوائية وسعة الخزان ومصدر المياه.",
        "hi": "अपना फार्म स्थान, खेती की विधि जैसे हाइड्रोपोनिक्स या एरोपोनिक्स, टैंक क्षमता और जल स्रोत जोड़कर शुरुआत करें।",
    },
    "geosense": {
        "en": "GeoSense shows you historical climate, regional air quality, and water chemistry data for your farm's Saudi location. These are reference ranges, not live measurements.",
        "ar": "يعرض لك GeoSense بيانات المناخ التاريخية وجودة الهواء وكيمياء المياه للمنطقة المحيطة بمزرعتك. هذه قيم مرجعية وليست قياسات حية.",
        "hi": "GeoSense आपके फार्म के सऊदी क्षेत्र के लिए ऐतिहासिक जलवायु, वायु गुणवत्ता और जल रसायन संदर्भ डेटा दिखाता है।",
    },
    "growthsense": {
        "en": "GrowthSense tells you the ideal pH, EC, temperature, and nutrient targets for your selected crop and growth stage based on verified research.",
        "ar": "يخبرك GrowthSense بالقيم المثالية للحموضة والملوحة ودرجة الحرارة والغذاء لمحصولك ومرحلة نموه المحددة.",
        "hi": "GrowthSense आपकी फसल और विकास चरण के अनुसार pH, EC, तापमान और पोषक तत्वों की आदर्श मात्रा बताता है।",
    },
    "cropguard": {
        "en": "CropGuard monitors your logged measurements and calculates a health score from zero to one hundred. Missing measurements lower your confidence level.",
        "ar": "يراقب CropGuard القياسات المسجلة ويحسب درجة الصحة من صفر إلى مئة. القياسات الناقصة تخفض مستوى الثقة في النتيجة.",
        "hi": "CropGuard आपके दर्ज माप की निगरानी करता है और 0 से 100 तक स्वास्थ्य स्कोर देता है। लापता माप भरोसेमंदता घटाते हैं।",
    },
    "yieldsense": {
        "en": "YieldSense contains a trained machine learning model for hydroponic lettuce. It requires leaf measurements to predict fresh biomass. For other crops it provides reference targets only.",
        "ar": "يحتوي YieldSense على نموذج تعلم آلي للخس المائي فقط. يتطلب قياسات الأوراق للتنبؤ بالكتلة الحيوية. للمحاصيل الأخرى يعطي قيماً مرجعية فقط.",
        "hi": "YieldSense में हाइड्रोपोनिक लेट्यूस के लिए प्रशिक्षित ML मॉडल है। ताजे बायोमास का अनुमान लगाने के लिए पत्ती माप ज़रूरी है।",
    },
    "aquaoptimizer": {
        "en": "AquaOptimizer tracks your water and nutrient use, calculates water-use efficiency, and suggests adjustments based on D3 Bologna research benchmarks.",
        "ar": "يتتبع AquaOptimizer استهلاك المياه والمغذيات ويحسب كفاءة استخدام المياه ويقترح التحسينات استناداً إلى معايير جامعة بولونيا.",
        "hi": "AquaOptimizer पानी और पोषक तत्वों का उपयोग ट्रैक करता है, WUE गणना करता है, और बोलोग्ना अनुसंधान बेंचमार्क के आधार पर सुझाव देता है।",
    },
    "farmlab": {
        "en": "FarmLab lets you test what-if scenarios before changing your farm. Compare nutrient concentrations, water volumes, or regional locations to see projected outcomes.",
        "ar": "يتيح لك FarmLab اختبار سيناريوهات افتراضية قبل تغيير مزرعتك. قارن تركيزات المغذيات وأحجام المياه ومواقع مختلفة.",
        "hi": "FarmLab आपको बदलाव करने से पहले what-if परिदृश्य परखने देता है। पोषक तत्व, पानी की मात्रा या स्थान की तुलना करें।",
    },
    "data_entry": {
        "en": "Log pH, EC, water temperature, or reservoir volume manually, upload a CSV file, or speak directly to AgriCopilot.",
        "ar": "سجّل قراءات الحموضة والملوحة ودرجة حرارة المياه يدوياً، أو ارفع ملف CSV، أو تحدث مباشرة مع المساعد الصوتي.",
        "hi": "पीएच, ईसी, पानी का तापमान या टैंक स्तर मैन्युअल रूप से दर्ज करें, सीएसवी अपलोड करें, या बोलकर जानकारी दें।",
    },
    "agri_copilot": {
        "en": "AgriCopilot is your AI agricultural assistant. Ask it questions about your farm in Arabic, Hindi, or English. It uses your actual data to give grounded answers.",
        "ar": "AgriCopilot هو مساعدك الزراعي الذكي. اسأله بالعربية أو الهندية أو الإنجليزية. يستند إلى بيانات مزرعتك الفعلية لإعطاء إجابات موثوقة.",
        "hi": "AgriCopilot आपका AI कृषि सहायक है। अरबी, हिंदी या अंग्रेजी में सवाल पूछें। यह आपके वास्तविक डेटा के आधार पर उत्तर देता है।",
    },
    "language_selection": {
        "en": "You can switch the platform language between Arabic, Hindi, and English at any time from your account settings.",
        "ar": "يمكنك التبديل بين العربية والهندية والإنجليزية في أي وقت من إعدادات حسابك.",
        "hi": "आप किसी भी समय अपनी खाता सेटिंग से अरबी, हिंदी और अंग्रेजी के बीच भाषा बदल सकते हैं।",
    },
    "alerts_recommendations": {
        "en": "Review active alerts and growth-stage recommendations here. Always confirm measurements before applying nutrient or water adjustments.",
        "ar": "راجع التنبيهات والتوصيات الخاصة بمرحلة النمو هنا، وتأكد من معايرة القياسات قبل تعديل المحلول المغذي.",
        "hi": "यहाँ सक्रिय अलर्ट और विकास चरण के अनुसार सुझाव देखें। किसी भी बदलाव से पहले अपने माप की पुष्टि जरूर करें।",
    },
    "roi_planning": {
        "en": "Use AquaOptimizer and FarmLab to compare water budgets and test scenarios before changing farm operations.",
        "ar": "استخدم محسن المياه ومختبر المزرعة لمقارنة ميزانية المياه واختبار السيناريوهات قبل تنفيذ أي تغيير.",
        "hi": "बदलाव करने से पहले पानी के बजट की तुलना करने और परिदृश्यों का परीक्षण करने के लिए एक्वाऑप्टिमाइज़र और फार्मलैब का उपयोग करें।",
    },
    "intelligence_modules": {
        "en": "You can switch between GeoSense, GrowthSense, CropGuard, YieldSense, AquaOptimizer, and FarmLab to inspect crop targets and simulations.",
        "ar": "يمكنك التنقل بين وحدات الذكاء الزراعي لمراجعة متطلبات المحصول ومراقبة الصحة وتوقعات الإنتاج وتحسين المياه.",
        "hi": "आप फसल मानक, स्वास्थ्य निगरानी, उपज अनुमान और जल बचत के लिए विभिन्न विश्लेषण मॉड्यूल देख सकते हैं।",
    },
}
