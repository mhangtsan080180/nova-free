import json
from tools.browser_tools import (
    chrome_execute_js,
    chrome_open_url,
    press_enter_key
)
from tools.task_state import (
    update_last_chrome_state,
    update_browser_context,
    get_browser_context
)


def chrome_get_dom_summary():
    js = r'''
    (function() {
        const items = [];

    function visible(el) {
        const r = el.getBoundingClientRect();
        const s = window.getComputedStyle(el);
        return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none";
    }

    document.querySelectorAll("a, button, input, textarea, [role='button'], [contenteditable='true']").forEach((el, i) => {
        if (!visible(el)) return;

        const r = el.getBoundingClientRect();

        items.push({
            index: i,
            tag: el.tagName.toLowerCase(),
            role: el.getAttribute("role") || "",
            type: el.getAttribute("type") || "",
            text: (el.innerText || el.value || el.placeholder || el.getAttribute("aria-label") || el.href || "").trim().slice(0, 200),
            x: Math.round(r.left + r.width / 2),
            y: Math.round(r.top + r.height / 2),
            href: el.href || ""
        });
    });

    return JSON.stringify({
        title: document.title,
        url: location.href,
        elements: items.slice(0, 120)
    });
    })();
    '''
    raw = chrome_execute_js(js)

    try:
        return json.loads(raw)
    except Exception:
        return {"raw": raw}


def observe_chrome():
    data = chrome_get_dom_summary()

    if not isinstance(data, dict):
        return {
            "status": "error",
            "raw": data
        }

    title = data.get("title", "")
    url = data.get("url", "")
    elements = data.get("elements", [])

    visible_labels = []

    for el in elements[:25]:
        txt = (el.get("text") or "").strip()

        if txt and txt not in visible_labels:
            visible_labels.append(txt)

    summary = (
        f"Page: {title}\n"
        f"URL: {url}\n"
        f"Elements visibles: "
        + ", ".join(visible_labels[:15])
    )

    result = {
        "status": "ok",
        "title": title,
        "url": url,
        "elements": elements,
        "summary": summary
    }

    update_last_chrome_state(result)
    update_browser_context(result)

    return result





def chrome_restore_last_context_if_needed():
    ctx = get_browser_context()

    if ctx.get("page_type") != "google_search":
        return

    url = ctx.get("url", "").strip()

    if not url:
        return

    chrome_open_url(url)


def chrome_click_text(text):
    chrome_restore_last_context_if_needed()

    target_value = str(text or "").strip()

    if not target_value:
        return "EMPTY_CLICK_TEXT_TARGET"

    if target_value.lower().startswith(("http://", "https://")):
        direct_open = chrome_open_url(target_value)
        return f"NAVIGATING:{target_value} | DIRECT_OPEN:{direct_open}"

    target_json = json.dumps(target_value, ensure_ascii=False)

    js = r"""
    (function() {
        const rawTarget = TARGET_JSON_PLACEHOLDER;

        function norm(s) {
            return String(s || "")
                .normalize("NFD")
                .replace(/[\u0300-\u036f]/g, "")
                .replace(/[’']/g, "")
                .replace(/[–—-]/g, " ")
                .replace(/[|:;,!?()[\]{}"]/g, " ")
                .replace(/\s+/g, " ")
                .trim()
                .toLowerCase();
        }

        function words(s) {
            const stop = new Set([
                "des", "les", "sur", "pour", "avec", "dans", "une", "aux",
                "the", "and", "www", "com", "http", "https"
            ]);

            return norm(s)
                .split(" ")
                .filter(w => {
                    if (!w) return false;
                    if (stop.has(w)) return false;
                    if (/^[0-9]+$/.test(w)) return true;
                    if (["ia", "ai"].includes(w)) return true;
                    return w.length >= 3;
                });
        }

        function visible(el) {
            const r = el.getBoundingClientRect();
            const s = window.getComputedStyle(el);
            return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none";
        }

        function labelOf(el) {
            return (
                el.innerText ||
                el.value ||
                el.placeholder ||
                el.getAttribute("aria-label") ||
                el.getAttribute("title") ||
                el.href ||
                ""
            );
        }

        function clean(value) {
            return String(value || "").replace(/\s+/g, " ").trim();
        }

        function baseHref(href) {
            return String(href || "").split("#")[0];
        }

        function navigate(item) {
            if (item.href) {
                item.el.scrollIntoView({block: "center", inline: "center"});

                item.el.dispatchEvent(new MouseEvent("mouseover", {
                    bubbles: true,
                    cancelable: true,
                    view: window
                }));

                item.el.dispatchEvent(new MouseEvent("mousedown", {
                    bubbles: true,
                    cancelable: true,
                    view: window
                }));

                item.el.dispatchEvent(new MouseEvent("mouseup", {
                    bubbles: true,
                    cancelable: true,
                    view: window
                }));

                item.el.click();

                window.location.href = item.href;

                return "NAVIGATING:" + item.href + " | " + clean(item.text).slice(0, 160);
            }

            item.el.scrollIntoView({block: "center", inline: "center"});
            item.el.click();
            return "CLICKED:" + clean(item.text).slice(0, 160);
        }

        function isBlockedGoogleNav(item) {
            const href = String(item.href || "").toLowerCase();
            const text = String(item.text || "").toLowerCase();

            if (href.includes("google.com/search?")) return true;
            if (href.includes("google.com/webhp")) return true;
            if (href.includes("accounts.google.")) return true;
            if (href.includes("support.google.")) return true;
            if (href.includes("policies.google.")) return true;
            if (href.includes("google.fr/intl")) return true;

            const badTexts = [
                "images",
                "vidéos",
                "videos",
                "actualités",
                "livres",
                "web",
                "outils",
                "applications google",
                "compte google",
                "aide sur l'accessibilité",
                "passer directement"
            ];

            return badTexts.some(t => text.includes(t));
        }

        const targetNorm = norm(rawTarget);
        const targetWords = words(rawTarget);
        const isUrlTarget = /^https?:\/\//i.test(rawTarget);

        const candidates = Array.from(document.querySelectorAll(
            "a[href], button, [role='button'], input[type='submit']"
        ))
        .filter(visible)
        .map((el, index) => {
            const rect = el.getBoundingClientRect();
            const href = el.href || el.getAttribute("href") || "";
            const text = clean(labelOf(el));
            const haystack = norm(text + " " + href);
            const tokenSet = new Set(words(text + " " + href));

            return {
                el,
                index,
                href,
                base: baseHref(href),
                text,
                haystack,
                tokenSet,
                y: Math.round(rect.top),
                x: Math.round(rect.left)
            };
        })
        .filter(item => item.text || item.href);

        if (isUrlTarget) {
            const normalizedTargetUrl = rawTarget.replace(/\/$/, "");

            const exactUrl = candidates.find(item =>
                String(item.href || "").replace(/\/$/, "") === normalizedTargetUrl
                || String(item.href || "").includes(rawTarget)
                || rawTarget.includes(String(item.href || ""))
            );

            if (exactUrl) {
                return navigate(exactUrl);
            }

            window.location.href = rawTarget;
            return "NAVIGATING:" + rawTarget;
        }

        const scored = candidates.map(item => {
            const matchedWords = targetWords.filter(w =>
                item.tokenSet.has(w) || (w.length >= 5 && item.haystack.includes(w))
            );

            let score = 0;

            if (targetNorm && item.haystack.includes(targetNorm)) {
                score += 100;
            }

            if (targetWords.length) {
                score += Math.round((matchedWords.length / targetWords.length) * 80);
            }

            if (item.href && !String(item.href).includes("#")) {
                score += 8;
            }

            if (item.href && item.href.startsWith("http")) {
                score += 5;
            }

            if (isBlockedGoogleNav(item)) {
                score -= 70;
            }

            if (item.y < 120) {
                score -= 20;
            }

            return {
                ...item,
                score,
                matchedWords
            };
        })
        .filter(item => item.score > 0);

        const byBase = new Map();

        for (const item of scored) {
            const key = item.base || item.href || String(item.index);
            const current = byBase.get(key);

            if (!current) {
                byBase.set(key, item);
                continue;
            }

            const itemNoHash = item.href && !item.href.includes("#");
            const currentNoHash = current.href && !current.href.includes("#");

            if (
                item.score > current.score
                || (item.score === current.score && itemNoHash && !currentNoHash)
                || (item.score === current.score && itemNoHash === currentNoHash && item.y < current.y)
            ) {
                byBase.set(key, item);
            }
        }

        const ranked = Array.from(byBase.values())
            .sort((a, b) => b.score - a.score || a.y - b.y || a.x - b.x);

        const best = ranked[0];

        if (!best || best.score < 45) {
            return "ELEMENT_NOT_FOUND";
        }

        const candidateUniverse = candidates
            .map(item => item.haystack)
            .join(" ");

        const requestedWordsMissingFromPage = targetWords.filter(w => {
            if (w.length < 4) return false;
            if (/^[0-9]+$/.test(w)) return false;
            return !candidateUniverse.includes(w);
        });

        const missingCriticalWords = requestedWordsMissingFromPage.filter(w => {
            return targetWords.length >= 4 && !best.haystack.includes(w);
        });

        const hyphenCriticalWords = [];

        String(rawTarget || "")
            .match(/[A-Za-zÀ-ÿ0-9]+(?:[-–—_]+[A-Za-zÀ-ÿ0-9]+)+/g)
            ?.forEach(group => {
                words(group).forEach(w => {
                    if (w.length >= 3 && !/^[0-9]+$/.test(w)) {
                        hyphenCriticalWords.push(w);
                    }
                });
            });

        const missingHyphenCriticalWords = Array.from(new Set(hyphenCriticalWords))
            .filter(w => !best.haystack.includes(w));

        if (missingHyphenCriticalWords.length >= 1) {
            return "REQUIRED_TARGET_WORDS_MISSING:" + missingHyphenCriticalWords.join(",");
        }

        if (missingCriticalWords.length >= 1 && best.score < 90) {
            return "REQUIRED_TARGET_WORDS_MISSING:" + missingCriticalWords.join(",");
        }

        return navigate(best);
    })();
    """.replace("TARGET_JSON_PLACEHOLDER", target_json)

    result = chrome_execute_js(js)
    result_text = str(result or "")

    if result_text.startswith("NAVIGATING:"):
        target_url = (
            result_text
            .replace("NAVIGATING:", "", 1)
            .split(" | ", 1)[0]
            .strip()
        )

        if target_url.lower().startswith(("http://", "https://")):
            forced_open = chrome_open_url(target_url)
            return f"{result_text} | FORCE_OPEN:{forced_open}"

    return result





def _nova_youtube_context_path():
    from pathlib import Path
    return Path(__file__).resolve().parents[1] / "memory" / "youtube_context.json"


def _nova_load_youtube_context():
    import json

    path = _nova_youtube_context_path()

    if not path.exists():
        return {}

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _nova_save_youtube_context_update(update):
    import json
    from datetime import datetime

    path = _nova_youtube_context_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    data = _nova_load_youtube_context()

    if not isinstance(update, dict):
        update = {}

    data.update(update)
    data["updated_at"] = datetime.now().isoformat()

    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    return data




def chrome_open_youtube_best_watch_url(text="", allow_shorts=False, prefer_long=True, timeout=10, exclude_previous=False):
    """Résout le meilleur résultat YouTube en vraie URL /watch?v=... puis l'ouvre directement.

    Cette fonction ne clique pas dans le DOM YouTube.
    Elle exploite d'abord window.ytInitialData, puis les hrefs visibles comme fallback.
    """
    import json
    import re
    import time
    import unicodedata

    target = str(text or "").strip()

    if not target:
        return "YOUTUBE_DIRECT_EMPTY_TARGET"

    context = _nova_load_youtube_context() if "_nova_load_youtube_context" in globals() else {}

    previous_urls = []

    for key in ["last_selected_url", "last_failed_url"]:
        value = str(context.get(key, "") or "").strip()
        if value:
            previous_urls.append(value.split("&list=", 1)[0])

    def norm(value):
        raw = str(value or "")
        raw = unicodedata.normalize("NFD", raw)
        raw = "".join(ch for ch in raw if unicodedata.category(ch) != "Mn")
        raw = raw.lower()
        raw = raw.replace("d.r.e", "dre")
        raw = raw.replace("d r e", "dre")
        raw = raw.replace("doctor dre", "dr dre")
        raw = raw.replace("featuring", "ft")
        raw = raw.replace("feat", "ft")
        raw = re.sub(r"[^a-z0-9]+", " ", raw)
        raw = re.sub(r"\s+", " ", raw).strip()
        return raw

    def words(value):
        stop = {
            "the", "and", "avec", "pour", "dans", "sur", "une", "des",
            "clip", "video", "vidéo", "long", "longue", "officiel", "official",
            "version", "youtube", "clique", "dessus", "cherche", "recherche",
            "trouve", "titre", "demande", "demandé", "demandee", "type", "truc",
            "machin", "page", "toute"
        }

        return [
            w for w in norm(value).split()
            if w and w not in stop and len(w) >= 2 and not w.isdigit()
        ]

    target_norm = norm(target)
    target_words = words(target)

    js = r"""
    (function() {
        function clean(v) {
            return String(v || "").replace(/\s+/g, " ").trim();
        }

        function durationToSeconds(value) {
            const text = String(value || "");
            const m = text.match(/\b(\d{1,2}):(\d{2})(?::(\d{2}))?\b/);

            if (!m) return 0;

            if (m[3]) {
                return parseInt(m[1], 10) * 3600 + parseInt(m[2], 10) * 60 + parseInt(m[3], 10);
            }

            return parseInt(m[1], 10) * 60 + parseInt(m[2], 10);
        }

        function titleFromRuns(obj) {
            if (!obj) return "";

            if (obj.simpleText) return clean(obj.simpleText);

            if (Array.isArray(obj.runs)) {
                return clean(obj.runs.map(r => r.text || "").join(""));
            }

            return "";
        }

        function addCandidate(list, item) {
            if (!item || !item.url) return;

            const key = String(item.url || "").split("&list=", 1)[0];

            if (!key) return;

            if (list.some(x => String(x.url || "").split("&list=", 1)[0] === key)) return;

            list.push(item);
        }

        const candidates = [];

        function addVideoRenderer(vr, source) {
            if (!vr || !vr.videoId) return;

            const title = titleFromRuns(vr.title);
            const lengthText = titleFromRuns(vr.lengthText);
            const durationSeconds = durationToSeconds(lengthText);

            const badges = JSON.stringify(vr.badges || vr.ownerBadges || vr.thumbnailOverlays || "").toLowerCase();

            const isShort =
                badges.includes("shorts") ||
                badges.includes("reel") ||
                (durationSeconds > 0 && durationSeconds <= 60 && title.toLowerCase().includes("#short"));

            addCandidate(candidates, {
                url: "https://www.youtube.com/watch?v=" + vr.videoId,
                videoId: vr.videoId,
                title: title,
                text: clean(title + " " + lengthText),
                durationSeconds: durationSeconds,
                isShort: isShort,
                isWatch: true,
                source: source || "videoRenderer"
            });
        }

        function addReelRenderer(rr, source) {
            if (!rr) return;

            const id = rr.videoId || rr.videoIdStr || "";

            if (!id) return;

            const title = titleFromRuns(rr.headline) || titleFromRuns(rr.title);

            addCandidate(candidates, {
                url: "https://www.youtube.com/shorts/" + id,
                videoId: id,
                title: title,
                text: title,
                durationSeconds: 0,
                isShort: true,
                isWatch: false,
                source: source || "reelRenderer"
            });
        }

        function walk(obj) {
            if (!obj || typeof obj !== "object") return;

            if (obj.videoRenderer) {
                addVideoRenderer(obj.videoRenderer, "ytInitialData.videoRenderer");
            }

            if (obj.compactVideoRenderer) {
                addVideoRenderer(obj.compactVideoRenderer, "ytInitialData.compactVideoRenderer");
            }

            if (obj.gridVideoRenderer) {
                addVideoRenderer(obj.gridVideoRenderer, "ytInitialData.gridVideoRenderer");
            }

            if (obj.reelItemRenderer) {
                addReelRenderer(obj.reelItemRenderer, "ytInitialData.reelItemRenderer");
            }

            if (obj.shortsLockupViewModel) {
                const model = obj.shortsLockupViewModel;
                const id = model.entityId || "";
                const title = clean(model.accessibilityText || "");

                if (id) {
                    addCandidate(candidates, {
                        url: "https://www.youtube.com/shorts/" + id,
                        videoId: id,
                        title: title,
                        text: title,
                        durationSeconds: 0,
                        isShort: true,
                        isWatch: false,
                        source: "ytInitialData.shortsLockupViewModel"
                    });
                }
            }

            if (Array.isArray(obj)) {
                for (const item of obj) walk(item);
                return;
            }

            for (const key of Object.keys(obj)) {
                const value = obj[key];

                if (value && typeof value === "object") {
                    walk(value);
                }
            }
        }

        try {
            if (window.ytInitialData) {
                walk(window.ytInitialData);
            }
        } catch(e) {}

        try {
            document.querySelectorAll("a[href]").forEach((a) => {
                const href = a.href || a.getAttribute("href") || "";
                const text = clean(
                    a.innerText ||
                    a.getAttribute("title") ||
                    a.getAttribute("aria-label") ||
                    ""
                );

                if (!href) return;

                if (href.includes("/watch?v=")) {
                    addCandidate(candidates, {
                        url: href.split("&list=", 1)[0],
                        title: text,
                        text: text,
                        durationSeconds: durationToSeconds(text),
                        isShort: false,
                        isWatch: true,
                        source: "dom.href.watch"
                    });
                }

                if (href.includes("/shorts/")) {
                    addCandidate(candidates, {
                        url: href,
                        title: text,
                        text: text,
                        durationSeconds: durationToSeconds(text),
                        isShort: true,
                        isWatch: false,
                        source: "dom.href.shorts"
                    });
                }
            });
        } catch(e) {}

        return JSON.stringify({
            url: location.href,
            title: document.title,
            count: candidates.length,
            candidates: candidates.slice(0, 120)
        });
    })();
    """

    deadline = time.time() + timeout
    data = {}
    last_raw = ""

    while time.time() < deadline:
        last_raw = str(chrome_execute_js(js) or "")

        try:
            data = json.loads(last_raw)
        except Exception:
            data = {}

        if isinstance(data, dict) and data.get("candidates"):
            break

        time.sleep(0.5)

    candidates = data.get("candidates", []) if isinstance(data, dict) else []

    if not candidates:
        return "YOUTUBE_DIRECT_NO_CANDIDATES:" + str(last_raw)[:300]

    scored = []

    for item in candidates:
        if not isinstance(item, dict):
            continue

        url = str(item.get("url", "") or "").strip()
        title = str(item.get("title", "") or item.get("text", "") or "").strip()
        blob = norm(title + " " + url + " " + str(item.get("text", "")))

        if not url:
            continue

        clean_url = url.split("&list=", 1)[0]

        if exclude_previous:
            blocked = False

            for prev in previous_urls:
                prev_clean = str(prev or "").split("&list=", 1)[0]

                if prev_clean and (prev_clean in clean_url or clean_url in prev_clean):
                    blocked = True
                    break

            if blocked:
                continue

        is_short = bool(item.get("isShort")) or "/shorts/" in url

        if is_short and not allow_shorts:
            continue

        is_watch = "/watch" in url or "watch?v=" in url

        if not is_watch and not allow_shorts:
            continue

        matched = [w for w in target_words if w in blob]

        score = 0

        if target_norm and target_norm in blob:
            score += 400

        if target_words:
            score += int((len(matched) / len(target_words)) * 300)

        if is_watch:
            score += 150

        if is_short:
            score -= 800

        duration = int(item.get("durationSeconds", 0) or 0)

        if prefer_long and duration >= 120:
            score += 100
        elif prefer_long and duration > 0 and duration < 90:
            score -= 200

        if "official" in blob or "officiel" in blob:
            score += 30

        if "lyrics" in blob or "lyric" in blob:
            score -= 80

        if "reaction" in blob:
            score -= 150

        if "cover" in blob:
            score -= 100

        if "shorts" in blob:
            score -= 500

        ratio = (len(matched) / len(target_words)) if target_words else 0

        scored.append({
            "score": score,
            "ratio": ratio,
            "url": clean_url,
            "title": title,
            "duration": duration,
            "source": item.get("source", ""),
            "matched": matched
        })

    scored.sort(key=lambda x: x["score"], reverse=True)

    if not scored:
        return "YOUTUBE_DIRECT_NO_VALID_WATCH_CANDIDATE"

    best = scored[0]

    if target_words and best["ratio"] < 0.45 and best["score"] < 250:
        return "YOUTUBE_DIRECT_NOT_CONFIDENT:" + json.dumps(best, ensure_ascii=False)

    opened = chrome_open_url(best["url"])

    if "_nova_save_youtube_context_update" in globals():
        _nova_save_youtube_context_update({
            "last_selected_url": best["url"],
            "last_selected_title": best["title"],
            "last_selected_score": best["score"],
            "last_selected_source": best["source"],
            "last_action": "chrome_open_youtube_best_watch_url"
        })

    time.sleep(3)

    try:
        verify_result = chrome_verify_youtube_video_started()
    except Exception as e:
        verify_result = "YOUTUBE_VERIFY_ERROR:" + str(e)

    payload = (
        "YOUTUBE_DIRECT_OPENED:"
        + best["url"]
        + " | "
        + best["title"][:180]
        + " | SCORE:"
        + str(best["score"])
        + " | SOURCE:"
        + str(best["source"])
        + " | OPEN:"
        + str(opened)
        + " | VERIFY:"
        + str(verify_result)
    )

    if "YOUTUBE_VIDEO_STARTED" not in str(verify_result):
        return "YOUTUBE_OPEN_NOT_CONFIRMED:" + payload

    return payload



def chrome_click_youtube_best_result(text="", allow_shorts=False, prefer_long=True, timeout=10, exclude_previous=False):
    return chrome_open_youtube_best_watch_url(
        text=text,
        allow_shorts=allow_shorts,
        prefer_long=prefer_long,
        timeout=timeout,
        exclude_previous=exclude_previous
    )

    """Clique le meilleur résultat YouTube correspondant au titre demandé.

    Règles :
    - préfère /watch?v=
    - rejette /shorts/ sauf demande explicite
    - évite les liens de navigation YouTube
    - tolère Dr Dre / Doctor Dre / D.R.E / ft / featuring
    """
    import json
    import time

    target = str(text or "").strip()

    if not target:
        return "YOUTUBE_BEST_RESULT_EMPTY_TARGET"

    context = _nova_load_youtube_context()
    previous_urls = []

    for key in ["last_selected_url", "last_failed_url"]:
        value = str(context.get(key, "") or "").strip()
        if value:
            previous_urls.append(value.split("&list=", 1)[0])

    target_json = json.dumps(target, ensure_ascii=False)
    excluded_urls_json = json.dumps(previous_urls, ensure_ascii=False)
    allow_shorts_js = "true" if allow_shorts else "false"
    prefer_long_js = "true" if prefer_long else "false"
    exclude_previous_js = "true" if exclude_previous else "false"

    js = r"""
    (function() {
        const rawTarget = TARGET_JSON_PLACEHOLDER;
        const allowShorts = ALLOW_SHORTS_PLACEHOLDER;
        const preferLong = PREFER_LONG_PLACEHOLDER;
        const excludePrevious = EXCLUDE_PREVIOUS_PLACEHOLDER;
        const excludedUrls = EXCLUDED_URLS_JSON_PLACEHOLDER;

        function norm(value) {
            return String(value || "")
                .normalize("NFD")
                .replace(/[\u0300-\u036f]/g, "")
                .replace(/[’']/g, "")
                .replace(/\bd\.?\s*r\.?\s*e\.?\b/g, "dre")
                .replace(/\bstill\s+d\s*r\s*e\b/g, "still dre")
                .replace(/\bdoctor\b/g, "dr")
                .replace(/\bfeaturing\b/g, "ft")
                .replace(/\bfeat\b/g, "ft")
                .replace(/[|:;,!?()[\]{}"]/g, " ")
                .replace(/[–—-]/g, " ")
                .replace(/\s+/g, " ")
                .trim()
                .toLowerCase();
        }

        function words(value) {
            const stop = new Set([
                "the", "and", "sur", "dans", "avec", "pour", "une", "des",
                "clip", "video", "vidéo", "officiel", "official", "version",
                "longue", "long", "titre", "youtube", "featuring", "feat", "ft"
            ]);

            return norm(value)
                .split(" ")
                .filter(w => {
                    if (!w) return false;
                    if (stop.has(w)) return false;
                    if (/^[0-9]+$/.test(w)) return false;
                    return w.length >= 2;
                });
        }

        function visible(el) {
            if (!el) return false;
            const r = el.getBoundingClientRect();
            const s = window.getComputedStyle(el);
            return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none";
        }

        function clean(value) {
            return String(value || "").replace(/\s+/g, " ").trim();
        }

        function extractDurationSeconds(text) {
            const matches = String(text || "").match(/\b(\d{1,2}):(\d{2})(?::(\d{2}))?\b/g) || [];
            let best = 0;

            for (const m of matches) {
                const parts = m.split(":").map(x => parseInt(x, 10));

                let seconds = 0;

                if (parts.length === 2) {
                    seconds = parts[0] * 60 + parts[1];
                } else if (parts.length === 3) {
                    seconds = parts[0] * 3600 + parts[1] * 60 + parts[2];
                }

                if (seconds > best) {
                    best = seconds;
                }
            }

            return best;
        }

        const targetNorm = norm(rawTarget);
        const targetWords = words(rawTarget);
        const criticalWords = targetWords.filter(w => !["dr", "dre", "d", "r", "e"].includes(w));

        const selectors = [
            "ytd-video-renderer a#video-title[href*='watch']",
            "ytd-rich-item-renderer a#video-title[href*='watch']",
            "a#video-title[href*='watch']",
            "a.yt-simple-endpoint[href*='/watch']",
            "a[href*='/watch?v=']",
            "a[href*='/shorts/']"
        ];

        const rawCandidates = [];

        for (const selector of selectors) {
            document.querySelectorAll(selector).forEach((el) => {
                if (!visible(el)) return;

                const href = el.href || el.getAttribute("href") || "";
                const container = el.closest(
                    "ytd-video-renderer, ytd-rich-item-renderer, ytd-reel-video-renderer, ytd-reel-shelf-renderer, ytd-grid-video-renderer"
                );

                const title = clean(
                    el.innerText ||
                    el.getAttribute("title") ||
                    el.getAttribute("aria-label") ||
                    ""
                );

                const containerText = clean(container ? container.innerText : "");
                const haystack = norm(title + " " + containerText + " " + href);

                const isShort = (
                    href.includes("/shorts/")
                    || haystack.includes(" shorts ")
                    || haystack.includes(" #shorts ")
                    || Boolean(el.closest("ytd-reel-shelf-renderer, ytd-reel-video-renderer"))
                );

                const isWatch = href.includes("/watch") || href.includes("watch?v=");
                const durationSeconds = extractDurationSeconds(containerText + " " + title);

                if (!href) return;
                if (!title && !containerText) return;

                rawCandidates.push({
                    el,
                    href,
                    title: title || containerText,
                    containerText,
                    haystack,
                    isShort,
                    isWatch,
                    durationSeconds,
                    y: Math.round(el.getBoundingClientRect().top),
                    x: Math.round(el.getBoundingClientRect().left)
                });
            });
        }

        const seen = new Set();
        const candidates = [];

        for (const item of rawCandidates) {
            const key = item.href.split("&list=")[0];

            if (seen.has(key)) continue;
            seen.add(key);
            candidates.push(item);
        }

        const scored = candidates.map(item => {
            let score = 0;

            const cleanHref = String(item.href || "").split("&list=", 1)[0];

            if (
                excludePrevious
                && excludedUrls.some(u => {
                    const cleanU = String(u || "").split("&list=", 1)[0];
                    return cleanU && (cleanHref.includes(cleanU) || cleanU.includes(cleanHref));
                })
            ) {
                score -= 10000;
            }

            const matched = targetWords.filter(w =>
                item.haystack.includes(w)
            );

            const missingCritical = criticalWords.filter(w =>
                !item.haystack.includes(w)
            );

            if (targetNorm && item.haystack.includes(targetNorm)) {
                score += 300;
            }

            if (targetWords.length) {
                score += Math.round((matched.length / targetWords.length) * 220);
            }

            if (item.isWatch) {
                score += 100;
            }

            if (item.isShort) {
                score -= allowShorts ? 0 : 600;
            }

            if (preferLong && item.durationSeconds >= 60) {
                score += 60;
            }

            if (preferLong && item.durationSeconds > 0 && item.durationSeconds < 60) {
                score -= 120;
            }

            if (item.y < 90) {
                score -= 40;
            }

            if (item.haystack.includes("guide")) {
                score -= 400;
            }

            if (item.haystack.includes("accueil") || item.haystack.includes("abonnements")) {
                score -= 400;
            }

            if (item.haystack.includes("remix") && targetNorm.includes("remix")) {
                score += 80;
            }

            if (item.haystack.includes("still") && targetNorm.includes("still")) {
                score += 70;
            }

            if (item.haystack.includes("snoop") && targetNorm.includes("snoop")) {
                score += 70;
            }

            if (item.haystack.includes("dax") && targetNorm.includes("dax")) {
                score += 70;
            }

            return {
                ...item,
                score,
                matched,
                missingCritical
            };
        })
        .filter(item => item.score > 0)
        .sort((a, b) => b.score - a.score || a.y - b.y || a.x - b.x);

        const best = scored[0];

        if (!best) {
            return "YOUTUBE_BEST_RESULT_NOT_FOUND";
        }

        if (!allowShorts && best.isShort) {
            return "YOUTUBE_REJECTED_SHORT_BEST_MATCH:" + best.title.slice(0, 160);
        }

        const requiredMatchRatio = targetWords.length >= 4 ? 0.45 : 0.35;
        const ratio = targetWords.length ? (best.matched.length / targetWords.length) : 0;

        if (ratio < requiredMatchRatio && best.score < 210) {
            return "YOUTUBE_TARGET_NOT_CONFIDENT:" + best.title.slice(0, 160);
        }

        best.el.scrollIntoView({block: "center", inline: "center"});
        window.location.href = best.href;

        return (
            "NAVIGATING:" + best.href +
            " | " + best.title.slice(0, 180) +
            " | SCORE:" + best.score +
            " | SHORT:" + best.isShort
        );
    })();
    """

    js = (
        js
        .replace("TARGET_JSON_PLACEHOLDER", target_json)
        .replace("EXCLUDED_URLS_JSON_PLACEHOLDER", excluded_urls_json)
        .replace("ALLOW_SHORTS_PLACEHOLDER", allow_shorts_js)
        .replace("PREFER_LONG_PLACEHOLDER", prefer_long_js)
        .replace("EXCLUDE_PREVIOUS_PLACEHOLDER", exclude_previous_js)
    )

    deadline = time.time() + timeout
    last_result = ""

    while time.time() < deadline:
        last_result = str(chrome_execute_js(js) or "")

        if last_result and not last_result.startswith("YOUTUBE_BEST_RESULT_NOT_FOUND"):
            if last_result.startswith("NAVIGATING:"):
                target_url = (
                    last_result
                    .replace("NAVIGATING:", "", 1)
                    .split(" | ", 1)[0]
                    .strip()
                )

                if target_url.lower().startswith(("http://", "https://")):
                    forced_open = chrome_open_url(target_url)
                    _nova_save_youtube_context_update({
                        "last_selected_url": target_url,
                        "last_selected_result": last_result,
                        "last_action": "chrome_click_youtube_best_result"
                    })

                    try:
                        time.sleep(2)
                        verify_result = chrome_verify_youtube_video_started()
                    except Exception as e:
                        verify_result = "YOUTUBE_VERIFY_ERROR:" + str(e)

                    if "YOUTUBE_VIDEO_STARTED" not in str(verify_result):
                        return f"YOUTUBE_OPEN_NOT_CONFIRMED:{last_result} | FORCE_OPEN:{forced_open} | VERIFY:{verify_result}"

                    return f"{last_result} | FORCE_OPEN:{forced_open} | VERIFY:{verify_result}"

            return last_result

        time.sleep(0.5)

    if last_result.startswith("NAVIGATING:"):
        target_url = (
            last_result
            .replace("NAVIGATING:", "", 1)
            .split(" | ", 1)[0]
            .strip()
        )

        if target_url.lower().startswith(("http://", "https://")):
            forced_open = chrome_open_url(target_url)

            try:
                time.sleep(2)
                verify_result = chrome_verify_youtube_video_started()
            except Exception as e:
                verify_result = "YOUTUBE_VERIFY_ERROR:" + str(e)

            if "YOUTUBE_VIDEO_STARTED" not in str(verify_result):
                return f"YOUTUBE_OPEN_NOT_CONFIRMED:{last_result} | FORCE_OPEN:{forced_open} | VERIFY:{verify_result}"

            return f"{last_result} | FORCE_OPEN:{forced_open} | VERIFY:{verify_result}"

    return last_result or "YOUTUBE_BEST_RESULT_NOT_FOUND"


def chrome_click_first_youtube_video(timeout=10):
    """Clique le premier vrai résultat vidéo YouTube visible.

    Cette fonction ne cherche pas le texte "première vidéo".
    Elle cible directement les liens vidéo réels de YouTube :
    ytd-video-renderer / a#video-title / href contenant /watch.
    """
    import time

    js = r"""
    (function() {
        function visible(el) {
            if (!el) return false;

            const r = el.getBoundingClientRect();
            const s = window.getComputedStyle(el);

            return (
                r.width > 0 &&
                r.height > 0 &&
                s.visibility !== "hidden" &&
                s.display !== "none"
            );
        }

        function cleanText(value) {
            return String(value || "")
                .replace(/\s+/g, " ")
                .trim();
        }

        const selectors = [
            "ytd-video-renderer a#video-title[href*='/watch']",
            "ytd-video-renderer a#video-title[href*='watch?v=']",
            "a#video-title[href*='/watch']",
            "a#video-title[href*='watch?v=']",
            "a.yt-simple-endpoint[href*='/watch']",
            "a.yt-simple-endpoint[href*='watch?v=']"
        ];

        const candidates = [];

        for (const selector of selectors) {
            document.querySelectorAll(selector).forEach((el) => {
                if (!visible(el)) return;

                const href = el.href || el.getAttribute("href") || "";
                const text = cleanText(
                    el.innerText ||
                    el.getAttribute("title") ||
                    el.getAttribute("aria-label") ||
                    ""
                );

                if (!href.includes("/watch") && !href.includes("watch?v=")) return;
                if (!text) return;

                const blockedContainer = el.closest(
                    "ytd-channel-renderer, ytd-playlist-renderer, ytd-reel-shelf-renderer"
                );

                if (blockedContainer) return;

                candidates.push({
                    el,
                    href,
                    text
                });
            });
        }

        const seen = new Set();
        const unique = [];

        for (const item of candidates) {
            if (seen.has(item.href)) continue;
            seen.add(item.href);
            unique.push(item);
        }

        const first = unique[0];

        if (!first) {
            return "YOUTUBE_FIRST_VIDEO_NOT_FOUND";
        }

        first.el.scrollIntoView({
            block: "center",
            inline: "center"
        });

        window.location.href = first.href;

        return "NAVIGATING:" + first.href + " | " + first.text.slice(0, 140);
    })();
    """

    deadline = time.time() + timeout
    last_result = ""

    while time.time() < deadline:
        last_result = str(chrome_execute_js(js) or "")

        if last_result and last_result != "YOUTUBE_FIRST_VIDEO_NOT_FOUND":
            return last_result

        time.sleep(0.5)

    return last_result or "YOUTUBE_FIRST_VIDEO_NOT_FOUND"


def chrome_click_first_google_result(timeout=10):
    """Clique le premier vrai résultat organique Google visible."""
    import time

    js = r"""
    (function() {
        function visible(el) {
            if (!el) return false;
            const r = el.getBoundingClientRect();
            const s = window.getComputedStyle(el);
            return (
                r.width > 0 &&
                r.height > 0 &&
                s.visibility !== "hidden" &&
                s.display !== "none"
            );
        }

        function cleanText(value) {
            return String(value || "").replace(/\s+/g, " ").trim();
        }

        function blockedHref(href) {
            if (!href) return true;
            const h = href.toLowerCase();

            return (
                h.includes("google.com/search?") ||
                h.includes("google.com/webhp") ||
                h.includes("accounts.google.") ||
                h.includes("support.google.") ||
                h.includes("policies.google.") ||
                h.includes("google.fr/intl") ||
                h.startsWith("javascript:")
            );
        }

        function blockedText(text) {
            const t = text.toLowerCase();
            const bad = [
                "images",
                "vidéos",
                "videos",
                "actualités",
                "livres",
                "web",
                "outils",
                "applications google",
                "compte google",
                "aide sur l'accessibilité",
                "passer directement"
            ];
            return bad.some(x => t.includes(x));
        }

        const candidates = [];

        document.querySelectorAll("a[href]").forEach((el) => {
            if (!visible(el)) return;

            const href = el.href || el.getAttribute("href") || "";
            if (blockedHref(href)) return;

            const text = cleanText(
                el.innerText ||
                el.getAttribute("aria-label") ||
                el.getAttribute("title") ||
                ""
            );

            if (!text || text.length < 8) return;
            if (blockedText(text)) return;

            const rect = el.getBoundingClientRect();

            if (rect.top < 120) return;

            candidates.push({
                el,
                href,
                text,
                y: rect.top,
                x: rect.left
            });
        });

        const seen = new Set();
        const unique = [];

        for (const item of candidates) {
            if (seen.has(item.href)) continue;
            seen.add(item.href);
            unique.push(item);
        }

        unique.sort((a, b) => {
            if (Math.abs(a.y - b.y) > 5) return a.y - b.y;
            return a.x - b.x;
        });

        const first = unique[0];

        if (!first) {
            return "GOOGLE_FIRST_RESULT_NOT_FOUND";
        }

        first.el.scrollIntoView({block: "center", inline: "center"});
        window.location.href = first.href;

        return "NAVIGATING:" + first.href + " | " + first.text.slice(0, 160);
    })();
    """

    deadline = time.time() + timeout
    last_result = ""

    while time.time() < deadline:
        last_result = str(chrome_execute_js(js) or "")

        if last_result and last_result != "GOOGLE_FIRST_RESULT_NOT_FOUND":
            return last_result

        time.sleep(0.5)

    return last_result or "GOOGLE_FIRST_RESULT_NOT_FOUND"


def chrome_fill_active_or_first_input(text):
    safe = text.replace("\\", "\\\\").replace("`", "\\`")

    js = f'''
    const value = `{safe}`;

    let el = document.activeElement;

    if (!el || !["INPUT", "TEXTAREA"].includes(el.tagName)) {{
        el = document.querySelector("textarea, input[type='text'], input[type='search'], input:not([type])");
    }}

    if (!el) {{
        "INPUT_NOT_FOUND";
    }} else {{
        el.focus();
        el.value = value;
        el.dispatchEvent(new Event("input", {{ bubbles: true }}));
        el.dispatchEvent(new Event("change", {{ bubbles: true }}));
        "FILLED";
    }}
    '''

    return chrome_execute_js(js)


def chrome_search_google(query):
    import urllib.parse

    url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(query)

    return chrome_open_url(url)


def chrome_wait_for_url_contains(fragment, timeout=10):
    import time

    deadline = time.time() + timeout
    fragment = str(fragment).lower()

    while time.time() < deadline:
        state = chrome_get_dom_summary()

        if isinstance(state, dict):
            url = str(state.get("url", "")).lower()

            if fragment in url:
                return {
                    "status": "ok",
                    "url": state.get("url", ""),
                    "title": state.get("title", "")
                }

        time.sleep(0.5)

    return {
        "status": "timeout",
        "fragment": fragment
    }


def chrome_wait_for_dom_ready(timeout=10):
    import time

    deadline = time.time() + timeout

    while time.time() < deadline:
        result = chrome_execute_js("document.readyState")

        if str(result).strip().lower() in ["complete", "interactive"]:
            return {
                "status": "ok",
                "readyState": str(result).strip()
            }

        time.sleep(0.5)

    return {
        "status": "timeout"
    }


def chrome_google_search_and_click(query, text):
    from urllib.parse import urlparse

    search_result = chrome_search_google(query)

    google_wait = chrome_wait_for_url_contains("google.", timeout=10)
    dom_wait = chrome_wait_for_dom_ready(timeout=10)

    click_result = chrome_click_text(text)

    navigation_wait = None

    if str(click_result).startswith("NAVIGATING:"):
        target_url = str(click_result).replace("NAVIGATING:", "", 1).strip()
        domain = urlparse(target_url).netloc.replace("www.", "")

        if domain:
            navigation_wait = chrome_wait_for_url_contains(domain, timeout=10)

    final_wait = chrome_wait_for_dom_ready(timeout=10)
    state = observe_chrome()

    return {
        "search": search_result,
        "google_wait": google_wait,
        "dom_wait": dom_wait,
        "click": click_result,
        "navigation_wait": navigation_wait,
        "final_wait": final_wait,
        "state": state
    }



def chrome_fill_chatgpt_input(text: str):

    safe = text.replace("`", "\\`")

    js = f"""
    (function() {{

        const ta = document.querySelector("textarea");

        if (ta) {{
            ta.value = "";
            ta.dispatchEvent(new Event("input", {{ bubbles: true }}));
        }}

        const editor =
            document.querySelector("div[contenteditable='true'][role='textbox']")
            || document.querySelector("[role='textbox'][contenteditable='true']")
            || document.querySelector("[contenteditable='true'][role='textbox']")
            || document.querySelector("[contenteditable='true']");

        if (!editor)
            return "CHATGPT_EDITOR_NOT_FOUND";

        editor.focus();

        editor.innerHTML = "<p>" + `{safe}` + "</p>";

        editor.dispatchEvent(new InputEvent("beforeinput", {{
            bubbles: true,
            cancelable: true,
            inputType: "insertText",
            data: `{safe}`
        }}));

        editor.dispatchEvent(new InputEvent("input", {{
            bubbles: true,
            inputType: "insertText",
            data: `{safe}`
        }}));

        return "CHATGPT_EDITOR_FILLED";

    }})();
    """

    return chrome_execute_js(js)



def chrome_submit_chatgpt():
    js = r"""
    (function() {
        const buttons = [...document.querySelectorAll("button")];

        const btn = buttons.find(b => {
            const aria = (b.getAttribute("aria-label") || "").toLowerCase();
            const r = b.getBoundingClientRect();
            return (
                r.width > 0
                && r.height > 0
                && !b.disabled
                && (
                    aria.includes("envoyer le prompt")
                    || aria.includes("send prompt")
                    || aria.includes("envoyer")
                    || aria.includes("send")
                )
            );
        });

        if (!btn)
            return "SEND_BUTTON_NOT_FOUND";

        btn.scrollIntoView({block: "center", inline: "center"});
        btn.click();

        return "CHATGPT_SUBMITTED_BY_VISIBLE_BUTTON";
    })();
    """

    result = chrome_execute_js(js)

    if result == "SEND_BUTTON_NOT_FOUND":
        from tools.browser_tools import press_enter_key
        enter = press_enter_key()
        return {
            "status": "fallback_enter",
            "result": enter
        }

    return result



def chrome_chatgpt_status():
    js = r"""
    (function() {
        const input =
            document.querySelector("[contenteditable='true'][role='textbox']")
            || document.querySelector("[contenteditable='true']")
            || document.querySelector("textarea");

        const buttons = [...document.querySelectorAll("button")];

        let hasSend = false;
        let hasStop = false;

        for (const btn of buttons) {
            const r = btn.getBoundingClientRect();
            if (r.width <= 0 || r.height <= 0) continue;

            const aria = (btn.getAttribute("aria-label") || "").toLowerCase();
            const text = (btn.innerText || "").toLowerCase();

            if (
                aria.includes("stop")
                || aria.includes("arrêter")
                || aria.includes("interrompre")
                || text.includes("stop")
                || text.includes("arrêter")
            ) {
                hasStop = true;
            }

            if (
                aria.includes("send")
                || aria.includes("envoyer")
                || text.includes("envoyer")
            ) {
                hasSend = true;
            }
        }

        const streaming =
            document.querySelector("[data-message-streaming='true']")
            || document.querySelector(".result-streaming")
            || document.querySelector("[aria-busy='true']");

        if (hasStop || streaming)
            return "GENERATING";

        if (input && hasSend)
            return "INPUT_READY";

        if (input)
            return "INPUT_READY";

        return "NO_INPUT";
    })();
    """

    return chrome_execute_js(js)


def chrome_get_last_assistant_message():
    js = r"""
    (function() {

        const candidates = [...document.querySelectorAll("[data-message-author-role='assistant']")];

        if (!candidates.length)
            return "NO_ASSISTANT_MESSAGE";

        const last = candidates[candidates.length - 1];

        return (last.innerText || "").trim().slice(-12000);

    })();
    """

    return chrome_execute_js(js)



def chrome_count_assistant_messages():
    js = r"""
    (function() {
        return String(document.querySelectorAll("[data-message-author-role='assistant']").length);
    })();
    """

    raw = chrome_execute_js(js)

    try:
        return int(str(raw).strip())
    except Exception:
        return 0


def chrome_get_assistant_message_at(index: int):
    js = f"""
    (function() {{
        const items = [...document.querySelectorAll("[data-message-author-role='assistant']")];

        if ({index} < 0 || {index} >= items.length)
            return "ASSISTANT_MESSAGE_NOT_FOUND";

        return (items[{index}].innerText || "").trim().slice(-12000);
    }})();
    """

    result = chrome_execute_js(js)

    if result == "CHATGPT_READY_FOR_REAL_ENTER":
        import subprocess
        import time

        script = """
        tell application "Google Chrome"
            activate
        end tell

        delay 0.2

        tell application "System Events"
            key code 36
        end tell
        """

        enter = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=5
        )

        if enter.stderr.strip():
            return {
                "status": "error",
                "js_result": result,
                "error": enter.stderr.strip()
            }

        return "CHATGPT_SUBMITTED_BY_NATIVE_ENTER"

    return result

def chrome_paste_text_native(text: str):
    import pyperclip
    import subprocess
    import time

    pyperclip.copy(text)

    focus_js = r'''
    (function() {
        const el =
            document.querySelector("div[contenteditable='true'][role='textbox']")
            || document.querySelector("[contenteditable='true'][role='textbox']")
            || document.querySelector("[contenteditable='true']")
            || document.querySelector("textarea");

        if (!el) return "CHATGPT_INPUT_NOT_FOUND";

        el.focus();
        return "CHATGPT_INPUT_FOCUSED";
    })();
    '''

    focused = chrome_execute_js(focus_js)

    time.sleep(0.2)

    script = '''
    tell application "Google Chrome"
        activate
    end tell

    delay 0.2

    tell application "System Events"
        keystroke "v" using command down
    end tell
    '''

    result = subprocess.run(
        ["osascript", "-e", script],
        capture_output=True,
        text=True,
        timeout=5
    )

    if result.stderr.strip():
        return {
            "status": "error",
            "focused": focused,
            "error": result.stderr.strip()
        }

    return {
        "status": "pasted",
        "focused": focused
    }



def chrome_verify_youtube_video_started():
    """Vérifie qu'une vraie vidéo YouTube est lancée."""
    from tools.browser_tools import chrome_get_active_title

    js = r"""
    (function() {
        const url = String(location.href || "");
        const title = String(document.title || "");

        const video = document.querySelector("video");
        const hasVideo = !!video;

        const currentTime = hasVideo ? Number(video.currentTime || 0) : 0;
        const duration = hasVideo ? Number(video.duration || 0) : 0;

        return JSON.stringify({
            url,
            title,
            hasVideo,
            currentTime,
            duration,
            isWatch: url.includes("/watch") || url.includes("watch?v="),
            isShort: url.includes("/shorts/")
        });
    })();
    """

    import json

    raw = chrome_execute_js(js)

    try:
        data = json.loads(raw)
    except Exception:
        data = {
            "raw": raw,
            "title": chrome_get_active_title()
        }

    url = str(data.get("url", "") or "")
    title = str(data.get("title", "") or "")

    if data.get("isShort"):
        _nova_save_youtube_context_update({
            "last_failed_url": url,
            "last_verify_result": "short_detected",
            "last_verify_title": title
        })
        return "YOUTUBE_VIDEO_IS_SHORT:" + url

    if data.get("isWatch"):
        _nova_save_youtube_context_update({
            "last_verified_watch_url": url,
            "last_verify_result": "watch_started",
            "last_verify_title": title
        })
        return "YOUTUBE_VIDEO_STARTED:" + title

    _nova_save_youtube_context_update({
        "last_failed_url": url,
        "last_verify_result": "not_watch_page",
        "last_verify_title": title
    })

    return "YOUTUBE_VIDEO_NOT_LAUNCHED:" + url




def _nova_ui_choices_path():
    from pathlib import Path
    return Path(__file__).resolve().parents[1] / "memory" / "ui_choices.json"


def _nova_save_ui_choices(payload):
    import json

    path = _nova_ui_choices_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    return str(path)


def _nova_load_ui_choices():
    import json

    path = _nova_ui_choices_path()

    if not path.exists():
        return {}

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def chrome_list_ui_choices(text="", context="", timeout=8, limit=8):
    """Liste des éléments UI cliquables possibles, sans cliquer."""
    import json
    import re
    import time
    import unicodedata
    from datetime import datetime

    target = str(text or "").strip()
    context = str(context or "").strip()

    if not target:
        return "UI_CHOICES_EMPTY_TARGET"

    def norm(value):
        raw = str(value or "")
        raw = unicodedata.normalize("NFD", raw)
        raw = "".join(ch for ch in raw if unicodedata.category(ch) != "Mn")
        raw = raw.lower()
        raw = re.sub(r"[^a-z0-9]+", " ", raw)
        raw = re.sub(r"\s+", " ", raw).strip()
        return raw

    def words(value):
        stop = {
            "le", "la", "les", "des", "du", "de", "un", "une", "dans",
            "sur", "pour", "avec", "clique", "clic", "ouvre", "ouvrir",
            "selectionne", "sélectionne", "choisis", "choisi", "dossier",
            "fichier", "onglet", "page", "bouton"
        }

        return [
            w for w in norm(value).split()
            if w and w not in stop and len(w) >= 2
        ]

    target_norm = norm(target)
    target_words = words(target)

    js = r"""
    (function() {
        const target = TARGET_JSON_PLACEHOLDER;

        function clean(v) {
            return String(v || "")
                .replace(/\u200b/g, "")
                .replace(/\s+/g, " ")
                .trim();
        }

        function visible(el) {
            if (!el) return false;
            const r = el.getBoundingClientRect();
            const s = window.getComputedStyle(el);
            return (
                r.width > 0 &&
                r.height > 0 &&
                s.visibility !== "hidden" &&
                s.display !== "none" &&
                r.bottom >= 0 &&
                r.right >= 0 &&
                r.top <= window.innerHeight &&
                r.left <= window.innerWidth
            );
        }

        function labelOf(el) {
            return clean(
                el.getAttribute("aria-label") ||
                el.getAttribute("title") ||
                el.getAttribute("data-tooltip") ||
                el.getAttribute("data-original-title") ||
                el.innerText ||
                el.textContent ||
                el.value ||
                el.placeholder ||
                el.href ||
                ""
            );
        }

        function typeOf(el) {
            const role = el.getAttribute("role") || "";
            const tag = String(el.tagName || "").toLowerCase();

            if (location.hostname.includes("drive.google.com")) {
                const blob = (
                    el.getAttribute("aria-label") ||
                    el.getAttribute("data-tooltip") ||
                    el.innerText ||
                    ""
                ).toLowerCase();

                if (blob.includes("dossier") || blob.includes("folder")) return "folder";
            }

            if (tag === "a") return "link";
            if (tag === "button" || role === "button") return "button";
            if (role) return role;

            return tag || "element";
        }

        function cssPath(el) {
            if (!el || !el.tagName) return "";

            const parts = [];
            let node = el;

            while (node && node.nodeType === 1 && parts.length < 6) {
                let part = node.tagName.toLowerCase();

                if (node.id) {
                    part += "#" + CSS.escape(node.id);
                    parts.unshift(part);
                    break;
                }

                const parent = node.parentElement;

                if (parent) {
                    const siblings = Array.from(parent.children).filter(
                        x => x.tagName === node.tagName
                    );

                    if (siblings.length > 1) {
                        part += ":nth-of-type(" + (siblings.indexOf(node) + 1) + ")";
                    }
                }

                parts.unshift(part);
                node = parent;
            }

            return parts.join(" > ");
        }

        const selectors = [
            "a[href]",
            "button",
            "[role='button']",
            "[role='link']",
            "[role='gridcell']",
            "[role='row']",
            "[aria-label]",
            "[title]",
            "[data-tooltip]",
            "[tabindex]"
        ];

        const seen = new Set();
        const candidates = [];

        for (const selector of selectors) {
            document.querySelectorAll(selector).forEach((el) => {
                if (!visible(el)) return;

                const label = labelOf(el);

                if (!label || label.length < 2) return;
                if (label.length > 800) return;

                const href = el.href || el.getAttribute("href") || "";
                const key = label + "|" + href + "|" + selector;

                if (seen.has(key)) return;
                seen.add(key);

                const id = "nova-ui-choice-" + String(candidates.length + 1);
                el.setAttribute("data-nova-ui-choice-id", id);

                candidates.push({
                    element_id: id,
                    label: label,
                    text: label,
                    href: href,
                    role: el.getAttribute("role") || "",
                    tag: String(el.tagName || "").toLowerCase(),
                    type: typeOf(el),
                    selector: selector,
                    css_path: cssPath(el),
                    page_url: location.href,
                    page_title: document.title
                });
            });
        }

        return JSON.stringify({
            status: "UI_RAW_CHOICES",
            page_url: location.href,
            page_title: document.title,
            host: location.hostname,
            query: target,
            count: candidates.length,
            candidates: candidates.slice(0, 250)
        });
    })();
    """

    js = js.replace(
        "TARGET_JSON_PLACEHOLDER",
        json.dumps(target, ensure_ascii=False)
    )

    deadline = time.time() + int(timeout or 8)
    data = {}
    last_raw = ""

    while time.time() < deadline:
        last_raw = str(chrome_execute_js(js) or "")

        try:
            data = json.loads(last_raw)
        except Exception:
            data = {}

        if isinstance(data, dict) and data.get("candidates"):
            break

        time.sleep(0.4)

    candidates = data.get("candidates", []) if isinstance(data, dict) else []

    if not candidates:
        payload = {
            "status": "UI_CHOICES_NO_CANDIDATES",
            "query": target,
            "context": context,
            "raw_preview": str(last_raw)[:500],
            "created_at": datetime.now().isoformat()
        }

        _nova_save_ui_choices(payload)

        return json.dumps(payload, ensure_ascii=False)

    scored = []

    for item in candidates:
        if not isinstance(item, dict):
            continue

        label = str(item.get("label", "") or item.get("text", "") or "").strip()
        href = str(item.get("href", "") or "").strip()

        if not label:
            continue

        blob = norm(label + " " + href + " " + str(item.get("type", "")))
        matched = [w for w in target_words if w in blob]
        ratio = (len(matched) / len(target_words)) if target_words else 0

        score = 0

        if target_norm and target_norm in blob:
            score += 500

        if target_words:
            score += int(ratio * 350)

        if norm(label) == target_norm:
            score += 250

        if href:
            score += 20

        if str(item.get("type", "")).lower() in ("folder", "link", "button"):
            score += 20

        if target_words and len(matched) == 0:
            continue

        scored.append({
            "score": score,
            "ratio": ratio,
            "matched": matched,
            **item
        })

    scored.sort(key=lambda x: x.get("score", 0), reverse=True)

    choices = []

    for idx, item in enumerate(scored[:int(limit or 8)], start=1):
        choices.append({
            "index": idx,
            "label": item.get("label", ""),
            "type": item.get("type", ""),
            "href": item.get("href", ""),
            "element_id": item.get("element_id", ""),
            "selector": item.get("selector", ""),
            "css_path": item.get("css_path", ""),
            "score": item.get("score", 0),
            "matched": item.get("matched", []),
            "page_url": item.get("page_url", ""),
            "page_title": item.get("page_title", "")
        })

    if not choices:
        payload = {
            "status": "UI_CHOICES_NO_RELEVANT_CANDIDATES",
            "query": target,
            "context": context,
            "raw_count": len(candidates),
            "created_at": datetime.now().isoformat()
        }

        _nova_save_ui_choices(payload)

        return json.dumps(payload, ensure_ascii=False)

    payload = {
        "status": "UI_CHOICES_READY",
        "query": target,
        "context": context,
        "page_url": data.get("page_url", ""),
        "page_title": data.get("page_title", ""),
        "count": len(choices),
        "choices": choices,
        "created_at": datetime.now().isoformat()
    }

    _nova_save_ui_choices(payload)

    return json.dumps(payload, ensure_ascii=False)


def _nova_current_page_snapshot():
    """Capture minimale de la page Chrome active.

    Utilisée par les actions générales pour vérifier si une action
    a réellement changé la page : URL, titre, hôte.
    """
    import json
    from datetime import datetime
    from urllib.parse import urlparse

    fallback = {
        "url": "",
        "title": "",
        "host": "",
        "captured_at": datetime.now().isoformat()
    }

    js = r"""
    (function() {
        return JSON.stringify({
            url: String(location.href || ""),
            title: String(document.title || ""),
            host: String(location.hostname || ""),
            captured_at: new Date().toISOString()
        });
    })();
    """

    try:
        raw = str(chrome_execute_js(js) or "").strip()

        data = json.loads(raw)

        if not isinstance(data, dict):
            return fallback

        url = str(data.get("url", "") or "")
        host = str(data.get("host", "") or "")

        if not host and url:
            try:
                host = urlparse(url).netloc
            except Exception:
                host = ""

        return {
            "url": url,
            "title": str(data.get("title", "") or ""),
            "host": host,
            "captured_at": str(data.get("captured_at", "") or datetime.now().isoformat())
        }

    except Exception:
        return fallback


def chrome_open_ui_choice(index=1):
    """Ouvre un choix UI numéroté mémorisé.

    V1.2 :
    - si le choix possède un href exploitable, on ouvre directement l'URL ;
    - sinon, on clique l'élément DOM ;
    - on ne prétend plus qu'un choix est ouvert sans signal vérifiable.
    """
    import json
    import time

    try:
        selected_index = int(str(index).strip())
    except Exception:
        return "UI_CHOICE_INVALID_INDEX:" + str(index)

    data = _nova_load_ui_choices()
    choices = data.get("choices", []) if isinstance(data, dict) else []

    if not choices:
        return "UI_CHOICE_NO_SAVED_CHOICES"

    if selected_index < 1 or selected_index > len(choices):
        return "UI_CHOICE_OUT_OF_RANGE:" + str(selected_index)

    choice = choices[selected_index - 1]

    element_id = str(choice.get("element_id", "") or "")
    label = str(choice.get("label", "") or choice.get("display_label", "") or "").strip()
    href = str(choice.get("href", "") or "").strip()
    css_path = str(choice.get("css_path", "") or "").strip()
    choice_type = str(choice.get("type", "") or "").strip()

    before = _nova_current_page_snapshot()

    def _nova_wait_for_navigation_change(before_snapshot, expected_url="", timeout=4.0, interval=0.25):
        """Attend un changement réel d'URL ou de titre avant de déclarer l'ouverture non confirmée."""
        deadline = time.time() + float(timeout or 4.0)
        before_url = str(before_snapshot.get("url", "") or "")
        before_title = str(before_snapshot.get("title", "") or "")
        last_snapshot = before_snapshot

        while time.time() < deadline:
            current = _nova_current_page_snapshot()
            last_snapshot = current

            current_url = str(current.get("url", "") or "")
            current_title = str(current.get("title", "") or "")

            if current_url != before_url or current_title != before_title:
                return current

            time.sleep(float(interval or 0.25))

        return last_snapshot

    # Cas général prioritaire : un choix de type lien avec href doit ouvrir l'URL,
    # pas dépendre d'un clic DOM fragile.
    if href and (
        href.startswith("http://")
        or href.startswith("https://")
        or href.startswith("/")
        or href.startswith("#")
    ):
        try:
            if href.startswith("/"):
                current_url = str(before.get("url", "") or "")
                base = current_url.split("/", 3)
                if len(base) >= 3:
                    href = base[0] + "//" + base[2] + href

            if href.startswith("#"):
                current_url = str(before.get("url", "") or "")
                href = current_url.split("#", 1)[0] + href

            opened = chrome_open_url(href)
            after = _nova_wait_for_navigation_change(
                before,
                expected_url=href,
                timeout=4.0,
                interval=0.25
            )

            before_url = str(before.get("url", "") or "")
            after_url = str(after.get("url", "") or "")
            before_title = str(before.get("title", "") or "")
            after_title = str(after.get("title", "") or "")

            payload = {
                "status": "UI_CHOICE_OPENED_BY_HREF",
                "index": selected_index,
                "label": label,
                "type": choice_type,
                "href": href,
                "opened": opened,
                "before": before,
                "after": after,
                "changed": bool(after_url != before_url or after_title != before_title)
            }

            if not payload["changed"] and href != before_url:
                # Même si le snapshot n'a pas bougé assez vite, on signale que l'URL a été envoyée.
                payload["status"] = "UI_CHOICE_HREF_SENT_NOT_CONFIRMED"

            return json.dumps(payload, ensure_ascii=False)

        except Exception as e:
            return "UI_CHOICE_HREF_OPEN_ERROR:" + str(e)

    js = r"""
    (function(elementId, cssPath) {
        function visible(el) {
            if (!el) return false;
            const r = el.getBoundingClientRect();
            const s = window.getComputedStyle(el);
            return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none";
        }

        let el = null;

        if (elementId) {
            try {
                el = document.querySelector("[data-nova-ui-choice-id='" + CSS.escape(elementId) + "']");
            } catch (e) {}
        }

        if (!el && cssPath) {
            try {
                el = document.querySelector(cssPath);
            } catch (e) {}
        }

        if (!el) {
            return "UI_CHOICE_ELEMENT_NOT_FOUND";
        }

        try {
            if (typeof el.scrollIntoView === "function") {
                el.scrollIntoView({block: "center", inline: "center"});
            }
        } catch (e) {}

        try {
            el.focus();
        } catch (e) {}

        try {
            el.click();
            return "UI_CHOICE_CLICK_SENT";
        } catch (e) {
            return "UI_CHOICE_CLICK_ERROR:" + String(e);
        }
    })(arguments[0], arguments[1]);
    """

    try:
        click_result = chrome_execute_js_with_args(js, [element_id, css_path])
    except NameError:
        escaped_element_id = element_id.replace("\\", "\\\\").replace("'", "\\'")
        escaped_css_path = css_path.replace("\\", "\\\\").replace("'", "\\'")
        fallback_js = js.replace("arguments[0]", "'" + escaped_element_id + "'").replace("arguments[1]", "'" + escaped_css_path + "'")
        click_result = chrome_execute_js(fallback_js)
    except Exception as e:
        return "UI_CHOICE_CLICK_EXCEPTION:" + str(e)

    after = _nova_wait_for_navigation_change(
        before,
        expected_url=href,
        timeout=4.0,
        interval=0.25
    )

    payload = {
        "status": "UI_CHOICE_CLICK_RESULT",
        "index": selected_index,
        "label": label,
        "type": choice_type,
        "href": href,
        "click_result": str(click_result),
        "before": before,
        "after": after,
        "changed": bool(
            str(before.get("url", "") or "") != str(after.get("url", "") or "")
            or str(before.get("title", "") or "") != str(after.get("title", "") or "")
        )
    }

    if not payload["changed"]:
        payload["status"] = "UI_CHOICE_CLICK_NOT_CONFIRMED"

    return json.dumps(payload, ensure_ascii=False)


def _nova_navigation_context_path():
    from pathlib import Path
    return Path(__file__).resolve().parents[1] / "memory" / "navigation_context.json"


def _nova_load_navigation_context():
    """Charge la mémoire de navigation universelle NOVA."""
    import json
    from datetime import datetime

    default = {
        "status": "NAVIGATION_CONTEXT_EMPTY",
        "event_type": "",
        "current_url": "",
        "current_title": "",
        "current_host": "",
        "previous_url": "",
        "previous_title": "",
        "selected_choice": {},
        "last_action_result": "",
        "history": [],
        "can_go_back": False,
        "updated_at": datetime.now().isoformat()
    }

    try:
        path = _nova_navigation_context_path()

        if not path.exists():
            return default

        data = json.loads(path.read_text(encoding="utf-8"))

        if not isinstance(data, dict):
            return default

        if not isinstance(data.get("history"), list):
            data["history"] = []

        return {**default, **data}

    except Exception:
        return default


def _nova_save_navigation_context(data):
    """Sauvegarde la mémoire de navigation universelle NOVA."""
    import json
    from datetime import datetime

    if not isinstance(data, dict):
        data = {}

    data["updated_at"] = datetime.now().isoformat()

    path = _nova_navigation_context_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    return {
        "status": "NAVIGATION_CONTEXT_SAVED",
        "path": str(path)
    }


def _nova_record_navigation_event(event_type, before=None, after=None, selected_choice=None, action_result=""):
    from datetime import datetime

    ctx = _nova_load_navigation_context()

    history = ctx.get("history", [])

    if not isinstance(history, list):
        history = []

    before = before or {}
    after = after or {}

    before_url = str(before.get("url", "") or "")
    after_url = str(after.get("url", "") or "")

    if before_url:
        if not history or str(history[-1].get("url", "") or "") != before_url:
            history.append({
                "url": before_url,
                "title": str(before.get("title", "") or ""),
                "host": str(before.get("host", "") or ""),
                "entered_at": datetime.now().isoformat()
            })

    if len(history) > 30:
        history = history[-30:]

    payload = {
        "status": "NAVIGATION_CONTEXT_READY",
        "event_type": str(event_type or ""),
        "current_url": after_url,
        "current_title": str(after.get("title", "") or ""),
        "current_host": str(after.get("host", "") or ""),
        "previous_url": before_url,
        "previous_title": str(before.get("title", "") or ""),
        "selected_choice": selected_choice or {},
        "last_action_result": str(action_result or "")[:500],
        "history": history,
        "can_go_back": len(history) > 0,
        "updated_at": datetime.now().isoformat()
    }

    _nova_save_navigation_context(payload)

    return payload


def _nova_focus_navigation_session_tab_if_needed(reason="observe"):
    """Focalise l'onglet lié à la session de navigation si NOVA en connaît un.

    Rôle :
    - éviter que retour / accueil / observe session agissent sur le mauvais onglet ;
    - ne jamais casser l'action si aucun contexte n'est disponible ;
    - rester générique : aucun profil YouTube, ChatGPT, Drive, etc.
    """
    reason = str(reason or "").strip()

    try:
        nav = _nova_load_navigation_context()
    except Exception as e:
        return {
            "status": "NAV_SESSION_CONTEXT_LOAD_ERROR",
            "reason": reason,
            "error": str(e)
        }

    if not isinstance(nav, dict):
        return {
            "status": "NAV_SESSION_NO_CONTEXT",
            "reason": reason
        }

    current_url = str(nav.get("current_url", "") or "").strip()
    current_title = str(nav.get("current_title", "") or "").strip()
    current_host = str(nav.get("current_host", "") or "").strip()
    previous_url = str(nav.get("previous_url", "") or "").strip()
    previous_title = str(nav.get("previous_title", "") or "").strip()

    targets = []

    for value in [
        current_url,
        current_title,
        current_host,
        previous_url,
        previous_title
    ]:
        value = str(value or "").strip()

        if value and value not in targets:
            targets.append(value)

    if not targets:
        return {
            "status": "NAV_SESSION_NO_TARGET",
            "reason": reason
        }

    try:
        before = _nova_current_page_snapshot()
    except Exception:
        before = {}

    before_url = str(before.get("url", "") or "").strip()
    before_title = str(before.get("title", "") or "").strip()
    before_host = str(before.get("host", "") or "").strip()

    if (
        (current_url and before_url == current_url)
        or (current_host and before_host == current_host)
        or (current_title and before_title == current_title)
    ):
        return {
            "status": "NAV_SESSION_ALREADY_ACTIVE",
            "reason": reason,
            "target": current_url or current_title or current_host,
            "before": before
        }

    focus_results = []

    for target in targets:
        try:
            from tools.browser_tools import focus_chrome_tab_containing

            result = str(focus_chrome_tab_containing(target))
            focus_results.append({
                "target": target,
                "result": result
            })

            lowered = result.lower()

            if (
                "chrome_tab_focused" in lowered
                or "tab_focused" in lowered
                or "focused" in lowered
                or "onglet" in lowered
            ):
                return {
                    "status": "NAV_SESSION_FOCUSED",
                    "reason": reason,
                    "target": target,
                    "result": result
                }

        except Exception as e:
            focus_results.append({
                "target": target,
                "error": str(e)
            })

    return {
        "status": "NAV_SESSION_FOCUS_NOT_CONFIRMED",
        "reason": reason,
        "targets": targets,
        "focus_results": focus_results
    }


def chrome_list_visible_ui_choices(context="", timeout=8, limit=80, session_guard=False):
    """Liste générique de ce qui est visible et actionnable sur la page actuelle."""
    import json
    import time
    from datetime import datetime

    context = str(context or "").strip()

    if session_guard:
        _nova_focus_navigation_session_tab_if_needed("observe")

    js = r"""
    (function() {
        function clean(v) {
            return String(v || "")
                .replace(/\u200b/g, "")
                .replace(/\s+/g, " ")
                .trim();
        }

        function visible(el) {
            if (!el) return false;
            const r = el.getBoundingClientRect();
            const s = window.getComputedStyle(el);

            return (
                r.width > 0 &&
                r.height > 0 &&
                s.visibility !== "hidden" &&
                s.display !== "none" &&
                r.bottom >= 0 &&
                r.right >= 0 &&
                r.top <= window.innerHeight &&
                r.left <= window.innerWidth
            );
        }

        function isDriveRow(el) {
            return (
                location.hostname.includes("drive.google.com") &&
                el &&
                el.getAttribute("role") === "row"
            );
        }

        function looksLikeDrivePrimaryName(value) {
            const text = clean(value);
            const lower = text.toLowerCase();

            if (!text || text.length < 2) return false;
            if (text.length > 180) return false;

            const exactNoise = new Set([
                "moi",
                "drive",
                "liste",
                "grille",
                "nouveau",
                "actualiser",
                "recherche avancée",
                "rechercher dans google drive",
                "autres actions (alt+a)",
                "plus d'infos (option+→)",
                "plus d’infos (option+→)"
            ]);

            if (exactNoise.has(lower)) return false;

            if (/^(partager|télécharger|telecharger|renommer|ajouter aux favoris|autres actions|plus d['’]?infos|propriétaire|proprietaire|dernière modification|derniere modification|taille)\b/i.test(text)) {
                return false;
            }

            if (/^\d{1,2}\s+(janv|janvier|févr|fevr|février|fevrier|mars|avr|avril|mai|juin|juil|juillet|août|aout|sept|septembre|oct|octobre|nov|novembre|déc|dec|décembre|decembre)\.?\s+\d{4}\b/i.test(text)) {
                return false;
            }

            if (/^\d+(?:[,.]\d+)?\s*(ko|mo|go|kb|mb|gb)\b/i.test(text)) {
                return false;
            }

            return true;
        }

        function cleanDrivePrimaryName(value) {
            let text = clean(value);

            text = text.replace(/\s+Google Colab$/i, "");
            text = text.replace(/\s+Dossier de couleur\s+\S+$/i, "");
            text = text.replace(/\s+—\s*$/i, "");
            text = clean(text);

            return text;
        }

        function driveRowPrimaryLabel(row) {
            if (!row) return "";

            const nodes = Array.from(row.querySelectorAll(
                "[data-tooltip], [aria-label], [title], span, div"
            )).slice(0, 120);

            for (const node of nodes) {
                const values = [
                    node.innerText,
                    node.textContent,
                    node.getAttribute("title"),
                    node.getAttribute("aria-label"),
                    node.getAttribute("data-tooltip"),
                    node.getAttribute("data-original-title")
                ];

                for (const raw of values) {
                    const candidate = cleanDrivePrimaryName(raw);

                    if (looksLikeDrivePrimaryName(candidate)) {
                        return candidate;
                    }
                }
            }

            const rowText = clean(row.innerText || row.textContent || "");

            if (rowText) {
                let candidate = rowText.split(
                    /\s+(?:moi|\d{1,2}\s+(?:janv|janvier|févr|fevr|février|fevrier|mars|avr|avril|mai|juin|juil|juillet|août|aout|sept|septembre|oct|octobre|nov|novembre|déc|dec|décembre|decembre)\.?\s+\d{4}|Partager|Télécharger|Telecharger|Renommer|Ajouter aux favoris|Autres actions)\b/i
                )[0];

                candidate = cleanDrivePrimaryName(candidate);

                if (looksLikeDrivePrimaryName(candidate)) {
                    return candidate;
                }
            }

            return "";
        }

        function labelOf(el) {
            if (isDriveRow(el)) {
                const driveLabel = driveRowPrimaryLabel(el);

                if (driveLabel) {
                    return driveLabel;
                }
            }

            return clean(
                el.getAttribute("aria-label") ||
                el.getAttribute("title") ||
                el.getAttribute("data-tooltip") ||
                el.getAttribute("data-original-title") ||
                el.innerText ||
                el.textContent ||
                el.value ||
                el.placeholder ||
                el.href ||
                ""
            );
        }

        function typeOf(el) {
            const role = el.getAttribute("role") || "";
            const tag = String(el.tagName || "").toLowerCase();
            const blob = clean(
                el.getAttribute("aria-label") ||
                el.getAttribute("data-tooltip") ||
                el.innerText ||
                el.textContent ||
                ""
            ).toLowerCase();

            if (location.hostname.includes("drive.google.com")) {
                let driveBlob = blob;

                if (role === "row") {
                    try {
                        driveBlob = clean(
                            blob + " " +
                            Array.from(el.querySelectorAll("[aria-label], [data-tooltip], [title]"))
                                .slice(0, 40)
                                .map(node => [
                                    node.getAttribute("aria-label") || "",
                                    node.getAttribute("data-tooltip") || "",
                                    node.getAttribute("title") || ""
                                ].join(" "))
                                .join(" ")
                        ).toLowerCase();
                    } catch(e) {}
                }

                if (driveBlob.includes("dossier") || driveBlob.includes("folder")) return "folder";
                if (driveBlob.includes("google colab") || driveBlob.includes(".ipynb")) return "notebook";
                if (driveBlob.includes(".pdf")) return "pdf";
                if (driveBlob.includes(".mp4") || driveBlob.includes(".mov") || driveBlob.includes(".avi")) return "video";
                if (driveBlob.includes(".doc") || driveBlob.includes(".docx")) return "document";
                if (role === "row") return "row";
            }

            if (tag === "a") return "link";
            if (tag === "button" || role === "button") return "button";
            if (role) return role;

            return tag || "element";
        }

        function cssPath(el) {
            if (!el || !el.tagName) return "";

            const parts = [];
            let node = el;

            while (node && node.nodeType === 1 && parts.length < 6) {
                let part = node.tagName.toLowerCase();

                if (node.id) {
                    part += "#" + CSS.escape(node.id);
                    parts.unshift(part);
                    break;
                }

                const parent = node.parentElement;

                if (parent) {
                    const siblings = Array.from(parent.children).filter(
                        x => x.tagName === node.tagName
                    );

                    if (siblings.length > 1) {
                        part += ":nth-of-type(" + (siblings.indexOf(node) + 1) + ")";
                    }
                }

                parts.unshift(part);
                node = parent;
            }

            return parts.join(" > ");
        }

        const selectors = [
            "[role='row']",
            "[role='gridcell']",
            "a[href]",
            "button",
            "[role='button']",
            "[role='link']",
            "[aria-label]",
            "[title]",
            "[data-tooltip]",
            "[tabindex]"
        ];

        const seen = new Set();
        const candidates = [];

        for (const selector of selectors) {
            document.querySelectorAll(selector).forEach((el) => {
                if (!visible(el)) return;

                const label = labelOf(el);

                if (!label || label.length < 2) return;
                if (label.length > 800) return;

                const lower = label.toLowerCase();

                // V2 : aucune option visible/actionnable n'est supprimée ici.
                // Les éléments sont gardés puis classés par catégorie côté Python.

                const href = el.href || el.getAttribute("href") || "";
                const type = typeOf(el);

                const dedupeLabel = lower
                    .replace(/dossier de couleur [a-zà-ÿ]+/g, "dossier")
                    .replace(/— autres actions.*$/g, "")
                    .replace(/\s+/g, " ")
                    .trim();

                const key = dedupeLabel + "|" + type + "|" + href;

                if (seen.has(key)) return;
                seen.add(key);

                const id = "nova-ui-choice-" + String(candidates.length + 1);
                el.setAttribute("data-nova-ui-choice-id", id);

                candidates.push({
                    element_id: id,
                    label: label,
                    text: label,
                    href: href,
                    role: el.getAttribute("role") || "",
                    tag: String(el.tagName || "").toLowerCase(),
                    type: type,
                    selector: selector,
                    css_path: cssPath(el),
                    page_url: location.href,
                    page_title: document.title
                });
            });
        }

        return JSON.stringify({
            status: "UI_VISIBLE_RAW_CHOICES",
            page_url: location.href,
            page_title: document.title,
            host: location.hostname,
            count: candidates.length,
            candidates: candidates.slice(0, 250)
        });
    })();
    """

    deadline = time.time() + int(timeout or 8)
    data = {}
    last_raw = ""

    while time.time() < deadline:
        last_raw = str(chrome_execute_js(js) or "")

        try:
            data = json.loads(last_raw)
        except Exception:
            data = {}

        if isinstance(data, dict) and data.get("candidates"):
            break

        time.sleep(0.4)

    candidates = data.get("candidates", []) if isinstance(data, dict) else []

    def _nova_compact_ui_label(label, type_value):
        import re

        raw = str(label or "")
        value = re.sub(r"\s+", " ", raw).strip()
        type_lower = str(type_value or "").lower().strip()

        # M6_LABEL_CLEANUP_V1
        # Transforme les URL M6+ brutes en libellés humains.
        if "m6.fr" in value.lower():
            from urllib.parse import urlparse

            try:
                parsed = urlparse(value)
                path_value = parsed.path.strip("/")
            except Exception:
                path_value = ""

            m6_known_labels = {
                "zoneinterdite24_24": "Zone interdite 24/24",
                "turbo24_24": "Turbo 24/24",
                "leliveby6play": "Le live by 6play",
            }

            if path_value in m6_known_labels:
                value = m6_known_labels[path_value]

            elif path_value.startswith("m6plus/"):
                slug = path_value.split("/")[-1]
                slug = re.sub(r"-m6-f_\d+$", "", slug, flags=re.IGNORECASE)
                slug = re.sub(r"-f_\d+$", "", slug, flags=re.IGNORECASE)
                slug = slug.replace("-", " ").replace("_", " ")
                slug = re.sub(r"\s+", " ", slug).strip()

                if slug:
                    value = slug[0].upper() + slug[1:]

            elif "-p_" in path_value or "-c_" in path_value:
                slug = path_value.split("/")[-1]
                slug = re.sub(r"-(?:p|c)_\d+.*$", "", slug, flags=re.IGNORECASE)
                slug = slug.replace("-", " ").replace("_", " ")
                slug = re.sub(r"\s+", " ", slug).strip()

                if slug:
                    value = slug[0].upper() + slug[1:]


        # Pour les lignes de fichiers/dossiers, on garde le nom utile,
        # mais le raw_label reste conservé dans le JSON.
        if type_lower in ("row", "folder", "file", "notebook", "document", "pdf", "video"):
            value = re.split(
                r"\s+(?:Partager|Télécharger|Telecharger|Renommer|Ajouter aux favoris|Autres actions|Ouvrir avec)\b",
                value,
                maxsplit=1,
                flags=re.IGNORECASE
            )[0].strip()

            value = re.split(
                r"\s+moi\s+\d{1,2}\s+[A-Za-zÀ-ÿ]+\.?\s+\d{4}\b",
                value,
                maxsplit=1,
                flags=re.IGNORECASE
            )[0].strip()

            value = re.sub(
                r"\s+\d+(?:[\.,]\d+)?\s*(?:Ko|Mo|Go|KB|MB|GB)\b.*$",
                "",
                value,
                flags=re.IGNORECASE
            ).strip()

            value = re.sub(r"\s+—\s*$", "", value).strip()

        if len(value) > 140:
            value = value[:137].rstrip() + "..."

        return value or raw[:140]


    def _nova_ui_choice_category(label, type_value, href):
        value = str(label or "")
        type_lower = str(type_value or "").lower().strip()
        href_lower = str(href or "").lower().strip()
        blob = (value + " " + type_lower + " " + href_lower).lower()

        if type_lower in ("video", "media", "audio"):
            return "Vidéos / médias"

        if type_lower in ("folder", "file", "notebook", "document", "pdf", "row"):
            return "Contenu"

        if "recherch" in blob:
            return "Recherche"

        if (
            "actualiser" in blob
            or value.lower().strip() in ("liste", "grille")
            or "vue" in blob
        ):
            return "Affichage / page"

        if (
            "bannière" in blob
            or "banniere" in blob
            or "gemini" in blob
            or "stockage" in blob
            or "sans frais" in blob
            or "essayer" in blob
        ):
            return "Services / annonces"

        if type_lower == "link" or value.lower().strip() in ("drive", "mon drive", "accueil"):
            return "Navigation / liens"

        if type_lower == "button":
            return "Actions"

        return "Autres"


    choices = []
    max_choices = int(limit or 80)
    page_url_for_priority = str(
        data.get("pageUrl", "")
        or data.get("page_url", "")
        or data.get("pageUrl".lower(), "")
        or ""
    )

    def _nova_normalize_choice_url(value):
        raw_url = str(value or "").strip()
        if not raw_url:
            return ""

        if raw_url.startswith("#"):
            return page_url_for_priority.split("#", 1)[0] + raw_url

        if raw_url.startswith("/"):
            try:
                base = page_url_for_priority.split("/", 3)
                if len(base) >= 3:
                    return base[0] + "//" + base[2] + raw_url
            except Exception:
                return raw_url

        return raw_url

    def _nova_is_same_page_choice_url(href):
        normalized_href = _nova_normalize_choice_url(href).split("#", 1)[0]
        normalized_page = page_url_for_priority.split("#", 1)[0]

        if not normalized_href or not normalized_page:
            return False

        return normalized_href == normalized_page

    def _nova_is_media_choice(item):
        import re

        if not isinstance(item, dict):
            return False

        href = str(item.get("href", "") or "").lower()
        label = str(
            item.get("label", "")
            or item.get("text", "")
            or item.get("display_label", "")
            or item.get("raw_label", "")
            or ""
        ).lower()
        choice_type = str(item.get("type", "") or "").lower()
        selector = str(item.get("selector", "") or "").lower()
        css_path = str(item.get("css_path", "") or item.get("cssPath", "") or "").lower()

        media_source = str(item.get("media_source", "") or "").lower()
        page_url = str(item.get("page_url", "") or item.get("pageUrl", "") or "").lower()
        page_title = str(item.get("page_title", "") or item.get("pageTitle", "") or "").lower()

        blob = " ".join([href, label, choice_type, selector, css_path, media_source, page_url, page_title])

        # M6_MEDIA_CLASSIFICATION_V1
        # Les pages M6+ utilisent beaucoup de liens/cards sans /video/.
        # On promeut les URL de programmes/replays en "Vidéos / médias".
        is_m6_context = (
            "m6.fr" in href
            or "m6.fr" in page_url
            or "m6+" in page_title
            or "m6plus" in href
        )

        if is_m6_context:
            m6_noise = [
                "/offre/",
                "/recherche",
                "/compte",
                "/login",
                "/connexion",
                "/abonnement",
                "#",
            ]

            m6_media_patterns = [
                "/m6plus/",
                "/zoneinterdite",
                "/turbo",
                "/morning-recap",
                "/leliveby6play",
                "/m6/",
                "/w9/",
                "/6ter/",
                "/gulli/",
                "/teva/",
                "/pp/",
                "-p_",
                "-c_",
                "_24",
                "replay",
                "episode",
                "emission",
                "programme",
                "serie",
                "cinema",
                "jeunesse",
                "info-et-societe",
                "divertissement",
            ]

            has_m6_media_url = any(pattern in href for pattern in m6_media_patterns)
            has_m6_noise_url = any(pattern in href for pattern in m6_noise)

            label_is_useful = (
                bool(label)
                and len(label) >= 6
                and not label.startswith("https://")
                and not label.startswith("http://")
                and "aller à l'accueil" not in label
                and "aller a l'accueil" not in label
                and "s'abonner" not in label
            )

            if has_m6_media_url and not has_m6_noise_url:
                return True

            if label_is_useful and has_m6_media_url:
                return True

        media_href_patterns = [
            "/watch?v=",
            "watch?v=",
            "youtu.be/",
            "/shorts/",
            "/video/",
            "/videos/",
            ".mp4",
            ".mov",
            ".webm",
            ".m4v",
            ".mp3",
            ".wav",
            ".ogg",
        ]

        if any(pattern in href for pattern in media_href_patterns):
            return True

        if choice_type in {"video", "media", "audio"}:
            return True

        # Une heure ou une durée seule ne suffit pas à classer en média.
        # Sinon GitHub/Hacker News remontent des timestamps en "Vidéos / médias".
        if (
            href
            and ("youtube.com" in href or "youtu.be" in href)
            and re.search(r"\b\d{1,2}:\d{2}(?::\d{2})?\b", label)
        ):
            return True

        # Contrat strict :
        # Un simple lien contenant le mot "vidéo" dans son libellé
        # ne doit PAS devenir un média.
        # Exemple : un lien Wikipédia "Jeu vidéo" reste Navigation / liens.
        media_control_phrases = [
            "reprendre la lecture",
            "mettre en pause",
            "plein écran",
            "plein ecran",
        ]

        if choice_type == "button" and any(phrase in label for phrase in media_control_phrases):
            return True

        media_control_words = [
            "pause",
            "play",
            "lecture",
            "volume",
            "son",
            "mute",
            "unmute",
            "player",
        ]

        if choice_type == "button":
            for word in media_control_words:
                pattern = r"(^|[^a-zà-ÿ0-9])" + re.escape(word) + r"([^a-zà-ÿ0-9]|$)"
                if re.search(pattern, label, flags=re.IGNORECASE):
                    return True

        structural_media_markers = [
            "video",
            "audio",
            "media",
            "player",
            "iframe",
        ]

        if choice_type in {"video", "audio", "media"}:
            return True

        if choice_type == "button" and any(marker in selector or marker in css_path for marker in structural_media_markers):
            return True

        return False

    def _nova_choice_priority(item):
        import re

        if not isinstance(item, dict):
            return 9000

        href = str(item.get("href", "") or "")
        label = str(
            item.get("label", "")
            or item.get("text", "")
            or item.get("display_label", "")
            or item.get("raw_label", "")
            or ""
        )
        choice_type = str(item.get("type", "") or "").lower()
        category = str(item.get("category", "") or "").lower()

        label_lower = label.lower()
        href_lower = href.lower()

        score = 500

        # Priorité haute : vrais médias ou contenus vidéo/audio.
        if _nova_is_media_choice(item):
            score -= 350

        # On évite de remonter le lien vers la page courante.
        if href and _nova_is_same_page_choice_url(href):
            score += 450

        # La navigation latérale doit passer après les contenus.
        sidebar_noise = [
            "accueil",
            "abonnements",
            "historique",
            "playlists",
            "à regarder plus tard",
            "a regarder plus tard",
            "vidéos \"j'aime\"",
            "videos \"j'aime\"",
            "vos vidéos",
            "vos videos",
            "téléchargements",
            "telechargements",
            "musique",
            "films et séries tv",
            "films et series tv",
            "direct",
            "votre chaîne",
            "votre chaine",
            "notifications",
            "menu du compte",
            "guide",
            "créer",
            "creer",
        ]

        if any(noise in label_lower for noise in sidebar_noise):
            score += 220

        # Les boutons de contrôle média restent utiles, mais après les liens médias.
        if choice_type == "button":
            if any(word in label_lower for word in ["pause", "lecture", "plein écran", "plein ecran", "son", "paramètres", "parametres"]):
                score -= 40
            else:
                score += 80

        # Les liens sans libellé utile descendent.
        if choice_type == "link" and len(label.strip()) < 3:
            score += 180

        # Les durées seules ne doivent pas passer devant les vrais titres.
        if re.fullmatch(r"\d{1,2}:\d{2}(?::\d{2})?", label.strip()):
            score += 140

        # Les URLs médias non courantes sont prioritaires.
        if href and _nova_is_media_choice(item) and not _nova_is_same_page_choice_url(href):
            score -= 220

        return score

    def _nova_is_raw_url_label(value):
        label = str(value or "").strip().lower()
        return (
            label.startswith("http://")
            or label.startswith("https://")
            or label.startswith("www.")
            or label in ("youtube.com", "youtu.be")
        )

    def _nova_label_quality(item):
        if not isinstance(item, dict):
            return -1000

        label = str(
            item.get("label", "")
            or item.get("text", "")
            or item.get("display_label", "")
            or item.get("raw_label", "")
            or ""
        ).strip()

        href = str(item.get("href", "") or "").strip()

        score = 0

        if label:
            score += min(len(label), 160)

        if _nova_is_raw_url_label(label):
            score -= 500

        if href and label and label.lower() not in href.lower():
            score += 200

        if len(label.split()) >= 3:
            score += 100

        return score

    def _nova_prefer_human_labels(items):
        by_href = {}
        output = []

        for item in items:
            if not isinstance(item, dict):
                continue

            href = str(item.get("href", "") or "").strip()

            if not href:
                output.append(item)
                continue

            current = by_href.get(href)

            if current is None or _nova_label_quality(item) > _nova_label_quality(current):
                by_href[href] = item

        seen_hrefs = set()

        for item in items:
            if not isinstance(item, dict):
                continue

            href = str(item.get("href", "") or "").strip()

            if not href:
                continue

            if href in seen_hrefs:
                continue

            selected = by_href.get(href)

            if selected:
                output.append(selected)
                seen_hrefs.add(href)

        return output

    def _nova_is_non_actionable_noise(item):
        import re

        if not isinstance(item, dict):
            return True

        href = str(item.get("href", "") or "").strip()
        label = str(
            item.get("label", "")
            or item.get("text", "")
            or item.get("display_label", "")
            or item.get("raw_label", "")
            or ""
        ).strip()

        try:
            from urllib.parse import urlparse
            page_host = urlparse(page_url_for_priority).netloc.lower()
        except Exception:
            page_host = ""

        href_lower = href.lower().strip()
        label_lower = label.lower().strip()

        # Hacker News : retirer les liens parasites.
        if "news.ycombinator.com" in page_host:
            if "vote?id=" in href_lower:
                return True

            if "from?site=" in href_lower:
                return True

            if "user?id=" in href_lower:
                return True

            if label_lower in {
                "hide",
                "login",
                "new",
                "past",
                "comments",
                "ask",
                "show",
                "jobs",
                "submit",
                "hacker news",
            }:
                return True

            if re.search(r"^\d+\s+(minute|minutes|hour|hours|day|days)\s+ago$", label_lower):
                return True

            if re.search(r"^\d+\s+(comment|comments)$", label_lower):
                return True

        # GitHub : retirer les liens d'habillage et d'authentification.
        if "github.com" in page_host:
            if label_lower in {
                "homepage",
                "pricing",
                "sign in",
                "sign up",
                "you must be signed in to change notification settings",
                "activity",
                "custom properties",
                "report repository",
                "learn more about github sponsors",
                "packages",
            }:
                return True

            if re.search(r"^\d+(?:[\.,]\d+)?k?\s+(stars|watching|forks)$", label_lower):
                return True

            if href_lower.startswith("https://github.com/") and label_lower.startswith("https://github.com/"):
                return True

        item_type = str(item.get("type", "") or "").strip().lower()
        role = str(item.get("role", "") or "").strip().lower()
        tag = str(item.get("tag", "") or "").strip().lower()

        if href:
            return False

        actionable_types = {
            "button",
            "link",
            "input",
            "textarea",
            "select",
            "combobox",
            "textbox",
            "searchbox",
            "folder",
            "file",
            "row",
            "pdf",
            "document",
            "notebook",
        }

        if item_type in actionable_types or role in actionable_types:
            return False

        non_actionable_types = {
            "relative-time",
            "time",
            "span",
            "img",
            "svg",
            "kbd",
            "nav",
            "navigation",
            "note",
            "div",
            "yt-formatted-string",
        }

        if item_type in non_actionable_types or tag in non_actionable_types:
            return True

        # Dates GitHub / Hacker News / timestamps techniques.
        if re.search(r"\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\b", label):
            return True

        if re.search(r"\b\d{10}\b", label) and re.search(r"\d{4}-\d{2}-\d{2}", label):
            return True

        if re.search(r"\bGMT[+-]?\d*\b", label, flags=re.IGNORECASE):
            return True

        if len(label) <= 1:
            return True

        return False


    def _nova_clean_m6_final_label(label, href):
        """Nettoie les libellés M6+ juste avant choices.append()."""
        import re
        from urllib.parse import urlparse, unquote

        value = re.sub(r"\s+", " ", str(label or "")).strip()
        href_value = str(href or "").strip()

        combined = (value + " " + href_value).lower()

        if "m6.fr" not in combined:
            return value

        # Si le label est déjà humain, on le garde.
        if value and not value.lower().startswith(("http://", "https://")):
            return value

        try:
            parsed = urlparse(href_value or value)
            path_value = unquote(parsed.path.strip("/"))
        except Exception:
            path_value = ""

        known = {
            "zoneinterdite24_24": "Zone interdite 24/24",
            "turbo24_24": "Turbo 24/24",
            "leliveby6play": "Le live by 6play",
        }

        if path_value in known:
            return known[path_value]

        if path_value.startswith("m6plus/"):
            slug = path_value.split("/")[-1]
            slug = re.sub(r"-m6-\d+-f_\d+$", "", slug, flags=re.IGNORECASE)
            slug = re.sub(r"-m6-f_\d+$", "", slug, flags=re.IGNORECASE)
            slug = re.sub(r"-f_\d+$", "", slug, flags=re.IGNORECASE)
            slug = slug.replace("-", " ").replace("_", " ")
            slug = re.sub(r"\s+", " ", slug).strip()

            if slug:
                return slug[0].upper() + slug[1:]

        if "-p_" in path_value or "-c_" in path_value:
            slug = path_value.split("/")[-1]
            slug = re.sub(r"-(?:p|c)_\d+.*$", "", slug, flags=re.IGNORECASE)
            slug = slug.replace("-", " ").replace("_", " ")
            slug = re.sub(r"\s+", " ", slug).strip()

            if slug:
                return slug[0].upper() + slug[1:]

        if path_value:
            slug = path_value.split("/")[-1]
            slug = re.sub(r"\d+_?\d*$", "", slug)
            slug = slug.replace("-", " ").replace("_", " ")
            slug = re.sub(r"\s+", " ", slug).strip()

            if slug and len(slug) >= 3:
                return slug[0].upper() + slug[1:]

        return value

    def _nova_contextual_choice_priority(item):
        import re

        if not isinstance(item, dict):
            return 999

        try:
            from urllib.parse import urlparse
            page_host = urlparse(page_url_for_priority).netloc.lower()
        except Exception:
            page_host = ""

        href = str(item.get("href", "") or "").strip().lower()
        label = str(
            item.get("label", "")
            or item.get("text", "")
            or item.get("display_label", "")
            or item.get("raw_label", "")
            or ""
        ).strip()

        label_lower = label.lower()
        item_type = str(item.get("type", "") or "").strip().lower()

        # YouTube : les vidéos restent prioritaires.
        if "youtube.com" in page_host or "youtu.be" in page_host:
            if "watch?v=" in href or "/shorts/" in href:
                return 0
            return 50

        # Hacker News : les vrais titres d'articles passent avant tout.
        if "news.ycombinator.com" in page_host:
            if len(label.split()) >= 4 and not label_lower.startswith("http"):
                return 0

            if href and "item?id=" in href:
                return 20

            return 200

        # GitHub : fichiers, dossiers, onglets de repo et issues avant header global.
        if "github.com" in page_host:
            if "(directory)" in label_lower or "(file)" in label_lower:
                return 0

            if label_lower in {
                "code",
                "issues",
                "pull requests",
                "actions",
                "projects",
                "security and quality",
                "insights",
                "releases",
                "branches",
                "tags",
                "go to file",
            }:
                return 10

            if re.search(r"#\d+", label_lower):
                return 30

            if len(label.split()) >= 4:
                return 40

            return 150

        return 100


    try:
        candidates = _nova_prefer_human_labels(candidates)
        candidates = [
            item for item in candidates
            if not _nova_is_non_actionable_noise(item)
        ]
        candidates = sorted(
            candidates,
            key=lambda item: (
                _nova_contextual_choice_priority(item),
                _nova_choice_priority(item)
            )
        )
    except Exception:
        pass

    for idx, item in enumerate(candidates[:max_choices], start=1):
        if not isinstance(item, dict):
            continue

        raw_label = str(item.get("label", "") or "")
        choice_type = str(item.get("type", "") or "")
        href = str(item.get("href", "") or "")
        display_label = _nova_compact_ui_label(raw_label, choice_type)
        # M6_FINAL_LABEL_CLEANUP_V3
        display_label = _nova_clean_m6_final_label(display_label, href)
        category = _nova_ui_choice_category(display_label, choice_type, href)

        try:
            if _nova_is_media_choice({
                "href": href,
                "label": display_label,
                "type": choice_type,
                "selector": str(item.get("selector", "") or ""),
                "css_path": str(item.get("css_path", "") or item.get("cssPath", "") or "")
            }) and not _nova_is_same_page_choice_url(href):
                category = "Vidéos / médias"
        except Exception:
            pass

        choices.append({
            "index": idx,
            "label": display_label,
            "display_label": display_label,
            "raw_label": raw_label,
            "type": choice_type,
            "category": category,
            "href": href,
            "element_id": str(item.get("element_id", "") or ""),
            "selector": str(item.get("selector", "") or ""),
            "css_path": str(item.get("css_path", "") or ""),
            "page_url": str(item.get("page_url", "") or data.get("page_url", "") or ""),
            "page_title": str(item.get("page_title", "") or data.get("page_title", "") or "")
        })

    if not choices:
        payload = {
            "status": "UI_CHOICES_NO_CANDIDATES",
            "query": "éléments visibles",
            "context": context,
            "raw_preview": str(last_raw)[:500],
            "created_at": datetime.now().isoformat()
        }

        _nova_save_ui_choices(payload)

        return json.dumps(payload, ensure_ascii=False)

    category_counts = {}

    for choice in choices:
        category = str(choice.get("category", "") or "Autres")
        category_counts[category] = category_counts.get(category, 0) + 1

    payload = {
        "status": "UI_CHOICES_READY",
        "query": "éléments visibles",
        "context": context,
        "page_url": data.get("page_url", ""),
        "page_title": data.get("page_title", ""),
        "count": len(choices),
        "category_counts": category_counts,
        "choices": choices,
        "created_at": datetime.now().isoformat()
    }

    _nova_save_ui_choices(payload)

    return json.dumps(payload, ensure_ascii=False)


def chrome_open_ui_choice_and_observe(index=1, limit=80):
    """Ouvre un choix UI, mémorise la navigation, puis reliste ce qui est visible."""
    import json
    import time
    from datetime import datetime

    try:
        selected_index = int(str(index).strip())
    except Exception:
        return "NAVIGATION_CHOICE_INVALID_INDEX:" + str(index)

    data = _nova_load_ui_choices()
    choices = data.get("choices", []) if isinstance(data, dict) else []

    selected_choice = {}

    if 1 <= selected_index <= len(choices):
        selected_choice = choices[selected_index - 1]

    choice_page_url = str(selected_choice.get("page_url", "") or data.get("page_url", "") or "")
    choice_page_title = str(selected_choice.get("page_title", "") or data.get("page_title", "") or "")

    if choice_page_url or choice_page_title:
        try:
            from tools.browser_tools import focus_chrome_tab_containing

            focus_target = choice_page_url or choice_page_title
            focus_chrome_tab_containing(focus_target)
            time.sleep(0.5)
        except Exception:
            pass

    before = _nova_current_page_snapshot()

    open_result = chrome_open_ui_choice(selected_index)

    time.sleep(1)

    after = _nova_current_page_snapshot()

    nav_context = _nova_record_navigation_event(
        event_type="open_ui_choice",
        before=before,
        after=after,
        selected_choice=selected_choice,
        action_result=open_result
    )

    list_raw = chrome_list_visible_ui_choices(
        context="after_open_choice:" + str(selected_choice.get("label", "")),
        timeout=8,
        limit=limit
    )

    try:
        list_data = json.loads(list_raw)
    except Exception:
        list_data = {
            "status": "UI_LIST_PARSE_ERROR",
            "raw": str(list_raw)[:500]
        }

    payload = {
        "status": "NAVIGATION_OPEN_AND_OBSERVED",
        "selected_index": selected_index,
        "selected_choice": selected_choice,
        "open_result": open_result,
        "open_verified": "UI_CHOICE_OPENED" in str(open_result),
        "before": before,
        "after": after,
        "navigation_context": nav_context,
        "list_status": list_data.get("status") if isinstance(list_data, dict) else "",
        "list_data": list_data,
        "created_at": datetime.now().isoformat()
    }

    return json.dumps(payload, ensure_ascii=False)


def _nova_navigation_back_fallback_url(before=None, nav=None):
    """Retour logique basé sur la mémoire NOVA si le navigateur ne revient pas."""
    before = before if isinstance(before, dict) else {}
    nav = nav if isinstance(nav, dict) else _nova_load_navigation_context()

    before_url = str(before.get("url", "") or "")
    before_host = str(before.get("host", "") or "")

    history = nav.get("history", [])

    if not isinstance(history, list):
        history = []

    def item_url(item):
        if not isinstance(item, dict):
            return ""
        return str(item.get("url", "") or "").strip()

    def item_host(item):
        if not isinstance(item, dict):
            return ""
        host = str(item.get("host", "") or "").strip()
        url = item_url(item)
        return host or _nova_host_from_url(url)

    selected = nav.get("selected_choice", {})

    # Cas prioritaire : on est dans Colab, et le choix vient de Drive.
    if before_host == "colab.research.google.com" and isinstance(selected, dict):
        selected_page_url = str(selected.get("page_url", "") or "").strip()

        if selected_page_url and "drive.google.com" in selected_page_url and selected_page_url != before_url:
            return selected_page_url

    # Cas prioritaire : Colab doit revenir au dernier dossier Drive connu.
    if before_host == "colab.research.google.com":
        for item in reversed(history):
            url = item_url(item)
            host = item_host(item)

            if url and url != before_url and host == "drive.google.com":
                return url

    previous_url = str(nav.get("previous_url", "") or "").strip()

    if previous_url and previous_url != before_url:
        previous_host = _nova_host_from_url(previous_url)

        if before_host == "colab.research.google.com" and previous_host == "drive.google.com":
            return previous_url

    # Fallback général : dernière URL différente et hôte différent.
    for item in reversed(history):
        url = item_url(item)
        host = item_host(item)

        if url and url != before_url and host and host != before_host:
            return url

    # Dernier recours : dernière URL différente.
    for item in reversed(history):
        url = item_url(item)

        if url and url != before_url:
            return url

    return ""



def chrome_focus_or_open_target_and_observe(target="", limit=80):
    """Focalise ou ouvre une cible d'onglet, puis applique l'observation générale.

    Couche universelle :
    - pas un profil YouTube ;
    - résout une cible humaine vers un onglet existant ou une URL connue ;
    - applique ensuite chrome_list_visible_ui_choices().
    """
    import json
    import time

    target_value = str(target or "").strip()
    lowered = target_value.lower().strip(" .,!?:;")

    if not target_value:
        return json.dumps({
            "status": "TARGET_OBSERVE_MISSING_TARGET",
            "target": target_value,
            "list_data": {}
        }, ensure_ascii=False)

    def resolve_target_url(value):
        raw = str(value or "").strip()
        low = raw.lower().strip(" .,!?:;")

        if raw.startswith("http://") or raw.startswith("https://"):
            return raw

        aliases = {
            "youtube": "https://www.youtube.com/",
            "you tube": "https://www.youtube.com/",
            "yt": "https://www.youtube.com/",
            "chatgpt": "https://chatgpt.com/",
            "chat gpt": "https://chatgpt.com/",
            "google": "https://www.google.com/",
            "drive": "https://drive.google.com/",
            "google drive": "https://drive.google.com/",
            "gmail": "https://mail.google.com/",
        }

        if low in aliases:
            return aliases[low]

        if "." in raw and " " not in raw:
            return "https://" + raw.replace("https://", "").replace("http://", "")

        return ""

    resolved_url = resolve_target_url(target_value)

    focus_result = ""
    focused = False
    open_result = ""

    try:
        from tools.browser_tools import focus_chrome_tab_containing
        focus_result = str(focus_chrome_tab_containing(target_value))
        focus_lower = focus_result.lower()
        focused = (
            "chrome_tab_focused" in focus_lower
            or "tab_focused" in focus_lower
            or "focused" in focus_lower
            or "onglet" in focus_lower and "focal" in focus_lower
        )
    except Exception as e:
        focus_result = "FOCUS_TARGET_ERROR:" + str(e)

    if not focused and resolved_url:
        try:
            from tools.browser_tools import chrome_open_url
            open_result = str(chrome_open_url(resolved_url))
            time.sleep(2.0)
        except Exception as e:
            try:
                open_result = str(chrome_open_url(resolved_url))
                time.sleep(2.0)
            except Exception as e2:
                open_result = "OPEN_TARGET_ERROR:" + str(e) + " | " + str(e2)

    list_raw = chrome_list_visible_ui_choices(
        context="after_focus_or_open_target:" + target_value,
        timeout=8,
        limit=int(limit or 80)
    )

    try:
        list_data = json.loads(str(list_raw))
    except Exception:
        list_data = {
            "status": "UI_CHOICES_RAW",
            "raw": str(list_raw)[:1200]
        }

    return json.dumps({
        "status": "TARGET_TAB_OBSERVED",
        "target": target_value,
        "resolved_url": resolved_url,
        "focused": focused,
        "focus_result": focus_result,
        "open_result": open_result,
        "list_status": list_data.get("status", ""),
        "list_data": list_data
    }, ensure_ascii=False)


def chrome_scroll_and_observe(direction="down", pixels=900, limit=80):
    """Fait défiler la page active puis reliste les choix visibles.

    Action universelle :
    - pas spécifique à YouTube ;
    - marche pour toute page web longue ;
    - sert à découvrir les éléments non visibles dans le viewport courant.
    """
    import json
    import time

    direction_value = str(direction or "down").lower().strip()
    limit_value = int(limit or 80)

    try:
        pixels_value = int(pixels or 900)
    except Exception:
        pixels_value = 900

    if pixels_value < 100:
        pixels_value = 900

    if direction_value in ("up", "haut", "remonte", "monte"):
        delta = -abs(pixels_value)
        mode = "relative"
    elif direction_value in ("top", "debut", "début"):
        delta = 0
        mode = "top"
    elif direction_value in ("bottom", "bas", "fin"):
        delta = 0
        mode = "bottom"
    else:
        delta = abs(pixels_value)
        mode = "relative"

    js = f"""
    (function() {{
        const beforeY = window.scrollY || document.documentElement.scrollTop || 0;
        const beforeH = document.documentElement.scrollHeight || document.body.scrollHeight || 0;

        if ("{mode}" === "top") {{
            window.scrollTo(0, 0);
        }} else if ("{mode}" === "bottom") {{
            window.scrollTo(0, beforeH);
        }} else {{
            window.scrollBy(0, {delta});
        }}

        return JSON.stringify({{
            status: "SCROLL_SENT",
            direction: "{direction_value}",
            mode: "{mode}",
            delta: {delta},
            before_y: beforeY,
            after_y: window.scrollY || document.documentElement.scrollTop || 0,
            scroll_height: beforeH,
            url: String(location.href || ""),
            title: String(document.title || "")
        }});
    }})();
    """

    scroll_raw = str(chrome_execute_js(js) or "")
    time.sleep(1.0)

    list_raw = chrome_list_visible_ui_choices(
        context="after_scroll_" + direction_value,
        timeout=8,
        limit=limit_value
    )

    try:
        scroll_data = json.loads(scroll_raw)
    except Exception:
        scroll_data = {
            "status": "SCROLL_RAW",
            "raw": scroll_raw[:500]
        }

    try:
        list_data = json.loads(str(list_raw))
    except Exception:
        list_data = {
            "status": "UI_CHOICES_RAW",
            "raw": str(list_raw)[:1000]
        }

    return json.dumps({
        "status": "SCROLL_AND_OBSERVE_DONE",
        "scroll": scroll_data,
        "list_status": list_data.get("status", ""),
        "list_data": list_data
    }, ensure_ascii=False)


def chrome_navigation_back(limit=80):
    """Retour navigateur puis fallback logique NOVA, puis reliste ce qui est visible."""
    import json
    import subprocess
    import time
    from datetime import datetime

    nav_before = _nova_load_navigation_context()

    session_focus_result = _nova_focus_navigation_session_tab_if_needed("back")

    before = _nova_current_page_snapshot()

    back_result = (
        "SESSION_FOCUS:"
        + str(session_focus_result.get("status", ""))
        + "|HISTORY_BACK_NOT_SENT"
    )

    try:
        chrome_execute_js("history.back(); 'HISTORY_BACK_SENT';")
        back_result += "|HISTORY_BACK_SENT"
    except Exception as e:
        back_result += "|HISTORY_BACK_JS_ERROR:" + str(e)[:180]

    time.sleep(2)

    after = _nova_current_page_snapshot()

    if str(after.get("url", "")) == str(before.get("url", "")):
        try:
            script = """
            tell application "Google Chrome" to activate
            delay 0.15
            tell application "System Events"
                key code 33 using {command down}
            end tell
            """

            proc = subprocess.run(
                ["osascript", "-e", script],
                capture_output=True,
                text=True,
                timeout=5
            )

            if proc.returncode == 0:
                back_result += "|TRUSTED_BACK_SENT"
            else:
                back_result += "|TRUSTED_BACK_ERROR:" + str(proc.stderr or proc.stdout or "").strip()[:180]

            time.sleep(2)
            after = _nova_current_page_snapshot()

        except Exception as e:
            back_result += "|TRUSTED_BACK_EXCEPTION:" + str(e)[:180]

    # Fallback déterministe : si l'URL n'a toujours pas changé,
    # on revient à l'URL logique précédente mémorisée par NOVA.
    if str(after.get("url", "")) == str(before.get("url", "")):
        fallback_url = _nova_navigation_back_fallback_url(
            before=before,
            nav=nav_before
        )

        if fallback_url:
            try:
                open_result = chrome_open_url(fallback_url)
                back_result += (
                    "|DETERMINISTIC_BACK_FALLBACK:"
                    + fallback_url[:180]
                    + "|OPEN:"
                    + str(open_result)[:120]
                )

                time.sleep(2)
                after = _nova_current_page_snapshot()

            except Exception as e:
                back_result += "|DETERMINISTIC_BACK_EXCEPTION:" + str(e)[:180]
        else:
            back_result += "|DETERMINISTIC_BACK_NO_FALLBACK"

    nav_context = _nova_record_navigation_event(
        event_type="back",
        before=before,
        after=after,
        selected_choice={},
        action_result=back_result
    )

    list_raw = chrome_list_visible_ui_choices(
        context="after_navigation_back",
        timeout=8,
        limit=limit
    )

    try:
        list_data = json.loads(list_raw)
    except Exception:
        list_data = {"status": "UI_LIST_PARSE_ERROR", "raw": str(list_raw)[:500]}

    payload = {
        "status": "NAVIGATION_BACK_DONE",
        "back_result": back_result,
        "before": before,
        "after": after,
        "navigation_context": nav_context,
        "list_status": list_data.get("status") if isinstance(list_data, dict) else "",
        "list_data": list_data,
        "created_at": datetime.now().isoformat()
    }

    return json.dumps(payload, ensure_ascii=False)


def chrome_navigation_home(limit=80):
    """Retour accueil selon le contexte courant, puis reliste ce qui est visible."""
    import json
    import time
    from datetime import datetime

    session_focus_result = _nova_focus_navigation_session_tab_if_needed("home")

    before = _nova_current_page_snapshot()
    nav = _nova_load_navigation_context()
    target_url = _nova_navigation_default_home_url(nav=nav, before=before)

    if not target_url:
        payload = {
            "status": "NAVIGATION_HOME_UNKNOWN",
            "before": before,
            "message": "Aucun accueil connu pour ce contexte.",
            "created_at": datetime.now().isoformat()
        }

        return json.dumps(payload, ensure_ascii=False)

    open_result = chrome_open_url(target_url)

    time.sleep(2)

    after = _nova_current_page_snapshot()

    nav_context = _nova_record_navigation_event(
        event_type="home",
        before=before,
        after=after,
        selected_choice={},
        action_result=open_result
    )

    list_raw = chrome_list_visible_ui_choices(
        context="after_navigation_home",
        timeout=8,
        limit=limit
    )

    try:
        list_data = json.loads(list_raw)
    except Exception:
        list_data = {"status": "UI_LIST_PARSE_ERROR", "raw": str(list_raw)[:500]}

    payload = {
        "status": "NAVIGATION_HOME_DONE",
        "target_url": target_url,
        "session_focus_result": session_focus_result,
        "open_result": str(open_result),
        "before": before,
        "after": after,
        "navigation_context": nav_context,
        "list_status": list_data.get("status") if isinstance(list_data, dict) else "",
        "list_data": list_data,
        "created_at": datetime.now().isoformat()
    }

    return json.dumps(payload, ensure_ascii=False)


def _nova_youtube_choices_path():
    from pathlib import Path
    return Path(__file__).resolve().parents[1] / "memory" / "youtube_choices.json"


def _nova_save_youtube_choices(payload):
    import json

    path = _nova_youtube_choices_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    return str(path)


def _nova_load_youtube_choices():
    import json

    path = _nova_youtube_choices_path()

    if not path.exists():
        return {}

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def chrome_list_youtube_watch_candidates(text="", allow_shorts=False, prefer_long=True, timeout=10, limit=6):
    """Liste les meilleurs vrais résultats YouTube et les mémorise.

    V2 :
    - ne clique pas ;
    - ne prend plus tous les liens /watch du DOM ;
    - privilégie les vrais containers YouTube : ytd-video-renderer / ytd-rich-item-renderer ;
    - extrait le titre depuis #video-title ;
    - canonicalise les URLs /watch?v=ID ;
    - rejette les titres pollués, playlists, Mix et candidats sans rapport.
    """
    import json
    import re
    import time
    import unicodedata
    from datetime import datetime

    target = str(text or "").strip()

    if not target:
        return "YOUTUBE_CHOICES_EMPTY_TARGET"

    def norm(value):
        raw = str(value or "")
        raw = unicodedata.normalize("NFD", raw)
        raw = "".join(ch for ch in raw if unicodedata.category(ch) != "Mn")
        raw = raw.lower()
        raw = raw.replace("d.r.e", "dre")
        raw = raw.replace("d r e", "dre")
        raw = raw.replace("doctor dre", "dr dre")
        raw = raw.replace("featuring", "ft")
        raw = raw.replace("feat", "ft")
        raw = re.sub(r"[^a-z0-9]+", " ", raw)
        raw = re.sub(r"\s+", " ", raw).strip()
        return raw

    def words(value):
        stop = {
            "the", "and", "avec", "pour", "dans", "sur", "une", "des",
            "clip", "video", "vidéo", "long", "longue", "officiel", "official",
            "version", "youtube", "clique", "dessus", "cherche", "recherche",
            "trouve", "titre", "demande", "demandé", "demandee", "type", "truc",
            "machin", "page", "toute", "music", "audio"
        }

        return [
            w for w in norm(value).split()
            if w and w not in stop and len(w) >= 2 and not w.isdigit()
        ]

    def canonical_watch_url(url):
        value = str(url or "")

        match = re.search(r"[?&]v=([A-Za-z0-9_-]{6,})", value)

        if not match:
            return ""

        return "https://www.youtube.com/watch?v=" + match.group(1)

    target_norm = norm(target)
    target_words = words(target)

    js = r"""
    (function() {
        function clean(v) {
            return String(v || "")
                .replace(/\u200b/g, "")
                .replace(/\s+/g, " ")
                .trim();
        }

        function durationToSeconds(value) {
            const text = String(value || "");
            const m = text.match(/\b(\d{1,2}):(\d{2})(?::(\d{2}))?\b/);

            if (!m) return 0;

            if (m[3]) {
                return parseInt(m[1], 10) * 3600 + parseInt(m[2], 10) * 60 + parseInt(m[3], 10);
            }

            return parseInt(m[1], 10) * 60 + parseInt(m[2], 10);
        }

        function addCandidate(list, item) {
            if (!item || !item.url || !item.title) return;

            const key = String(item.url || "").split("&list=", 1)[0];

            if (!key) return;

            if (list.some(x => String(x.url || "").split("&list=", 1)[0] === key)) return;

            list.push(item);
        }

        function extractFromRenderer(renderer, source) {
            if (!renderer) return null;

            const titleLink =
                renderer.querySelector("a#video-title[href*='/watch?v=']") ||
                renderer.querySelector("a.yt-simple-endpoint#video-title[href*='/watch?v=']") ||
                renderer.querySelector("h3 a[href*='/watch?v=']") ||
                renderer.querySelector("a[href*='/watch?v=']");

            if (!titleLink) return null;

            const href = titleLink.href || titleLink.getAttribute("href") || "";

            if (!href.includes("/watch") && !href.includes("watch?v=")) return null;

            let title = clean(
                titleLink.getAttribute("title") ||
                titleLink.getAttribute("aria-label") ||
                titleLink.textContent ||
                ""
            );

            const titleNode =
                renderer.querySelector("#video-title") ||
                renderer.querySelector("yt-formatted-string#video-title");

            if ((!title || title.length < 3) && titleNode) {
                title = clean(
                    titleNode.getAttribute("title") ||
                    titleNode.getAttribute("aria-label") ||
                    titleNode.textContent ||
                    ""
                );
            }

            if (!title) return null;

            const durationNode =
                renderer.querySelector("ytd-thumbnail-overlay-time-status-renderer span") ||
                renderer.querySelector("ytd-thumbnail-overlay-time-status-renderer") ||
                renderer.querySelector(".ytd-thumbnail-overlay-time-status-renderer") ||
                renderer.querySelector("span#text");

            const durationText = clean(durationNode ? durationNode.textContent : "");
            const durationSeconds = durationToSeconds(durationText);

            return {
                url: href,
                title: title,
                durationText: durationText,
                durationSeconds: durationSeconds,
                text: clean(title + " " + durationText),
                isWatch: true,
                isShort: false,
                source: source
            };
        }

        const candidates = [];

        const rendererSelectors = [
            "ytd-video-renderer",
            "ytd-rich-item-renderer",
            "ytd-grid-video-renderer",
            "ytd-compact-video-renderer"
        ];

        for (const selector of rendererSelectors) {
            document.querySelectorAll(selector).forEach((renderer) => {
                const item = extractFromRenderer(renderer, selector);
                addCandidate(candidates, item);
            });
        }

        document.querySelectorAll("a#video-title[href*='/watch?v=']").forEach((a) => {
            const href = a.href || a.getAttribute("href") || "";
            const title = clean(
                a.getAttribute("title") ||
                a.getAttribute("aria-label") ||
                a.textContent ||
                ""
            );

            addCandidate(candidates, {
                url: href,
                title: title,
                durationText: "",
                durationSeconds: 0,
                text: title,
                isWatch: true,
                isShort: false,
                source: "a#video-title"
            });
        });

        return JSON.stringify({
            pageUrl: location.href,
            pageTitle: document.title,
            count: candidates.length,
            candidates: candidates.slice(0, 80)
        });
    })();
    """

    deadline = time.time() + timeout
    data = {}
    last_raw = ""

    while time.time() < deadline:
        last_raw = str(chrome_execute_js(js) or "")

        try:
            data = json.loads(last_raw)
        except Exception:
            data = {}

        if isinstance(data, dict) and data.get("candidates"):
            break

        time.sleep(0.5)

    candidates = data.get("candidates", []) if isinstance(data, dict) else []

    if not candidates:
        payload = {
            "status": "YOUTUBE_CHOICES_NO_CANDIDATES",
            "query": target,
            "raw_preview": str(last_raw)[:500],
            "created_at": datetime.now().isoformat()
        }

        _nova_save_youtube_choices(payload)

        return json.dumps(payload, ensure_ascii=False)

    scored = []
    seen_urls = set()

    for item in candidates:
        if not isinstance(item, dict):
            continue

        raw_url = str(item.get("url", "") or "").strip()
        url = canonical_watch_url(raw_url)
        title = str(item.get("title", "") or item.get("text", "") or "").strip()

        if not url or not title:
            continue

        if url in seen_urls:
            continue

        seen_urls.add(url)

        title_clean = re.sub(r"\s+", " ", title).strip()
        title_norm = norm(title_clean)
        blob = norm(title_clean + " " + str(item.get("text", "")) + " " + url)

        # Rejets stricts : titres trop pollués ou blocs non vidéo.
        polluted_markers = [
            "playlist",
            "mix 50",
            "en direct",
            "liveplaylist",
            "gorgeous place",
            "christmas tv",
            "frameart",
            "vintage art",
            "diddy terrorisait",
        ]

        if any(marker in title_norm for marker in polluted_markers):
            continue

        if len(title_clean) > 180:
            continue

        if title_norm.count(" ") < 1:
            continue

        matched = [w for w in target_words if w in blob]
        ratio = (len(matched) / len(target_words)) if target_words else 0

        # Si la requête contient plusieurs mots forts, on refuse les résultats sans rapport.
        if target_words and len(matched) == 0:
            continue

        if len(target_words) >= 3 and len(matched) < 2:
            continue

        score = 0

        if target_norm and target_norm in blob:
            score += 500

        if target_words:
            score += int(ratio * 350)

        score += 120

        duration = int(item.get("durationSeconds", 0) or 0)

        if prefer_long and duration >= 120:
            score += 80

        if prefer_long and duration > 0 and duration < 90:
            score -= 120

        if "official" in blob or "officiel" in blob:
            score += 60

        if "music video" in blob:
            score += 60

        if "lyrics" in blob or "lyric" in blob:
            score -= 70

        if "reaction" in blob:
            score -= 180

        if "cover" in blob:
            score -= 120

        if "shorts" in blob:
            score -= 500

        scored.append({
            "score": score,
            "ratio": ratio,
            "url": url,
            "title": title_clean,
            "duration": duration,
            "durationText": str(item.get("durationText", "") or ""),
            "source": str(item.get("source", "") or ""),
            "matched": matched
        })

    scored.sort(key=lambda x: x["score"], reverse=True)

    choices = []

    for idx, item in enumerate(scored[:int(limit or 6)], start=1):
        choices.append({
            "index": idx,
            "title": item["title"],
            "url": item["url"],
            "score": item["score"],
            "duration": item["duration"],
            "durationText": item["durationText"],
            "source": item["source"],
            "matched": item["matched"]
        })

    if not choices:
        payload = {
            "status": "YOUTUBE_CHOICES_NO_RELEVANT_CANDIDATES",
            "query": target,
            "raw_count": len(candidates),
            "created_at": datetime.now().isoformat()
        }

        _nova_save_youtube_choices(payload)

        return json.dumps(payload, ensure_ascii=False)

    payload = {
        "status": "YOUTUBE_CHOICES_READY",
        "query": target,
        "count": len(choices),
        "choices": choices,
        "created_at": datetime.now().isoformat()
    }

    _nova_save_youtube_choices(payload)

    try:
        if "_nova_save_youtube_context_update" in globals():
            _nova_save_youtube_context_update({
                "last_search_query": target,
                "last_choice_count": len(choices),
                "last_action": "chrome_list_youtube_watch_candidates_v2"
            })
    except Exception:
        pass

    return json.dumps(payload, ensure_ascii=False)

def chrome_open_youtube_choice(index=1):
    """Ouvre directement le choix YouTube numéroté mémorisé."""
    import json
    import time

    try:
        selected_index = int(str(index).strip())
    except Exception:
        return "YOUTUBE_CHOICE_INVALID_INDEX:" + str(index)

    data = _nova_load_youtube_choices()

    choices = data.get("choices", []) if isinstance(data, dict) else []

    if not choices:
        return "YOUTUBE_CHOICE_NO_SAVED_CHOICES"

    if selected_index < 1 or selected_index > len(choices):
        return "YOUTUBE_CHOICE_OUT_OF_RANGE:" + str(selected_index)

    choice = choices[selected_index - 1]

    url = str(choice.get("url", "") or "").strip()
    title = str(choice.get("title", "") or "").strip()

    if not url:
        return "YOUTUBE_CHOICE_EMPTY_URL:" + str(selected_index)

    opened = chrome_open_url(url)

    try:
        if "_nova_save_youtube_context_update" in globals():
            _nova_save_youtube_context_update({
                "last_selected_url": url,
                "last_selected_title": title,
                "last_selected_index": selected_index,
                "last_action": "chrome_open_youtube_choice"
            })
    except Exception:
        pass

    time.sleep(3)

    try:
        verify_result = chrome_verify_youtube_video_started()
    except Exception as e:
        verify_result = "YOUTUBE_VERIFY_ERROR:" + str(e)

    payload = (
        "YOUTUBE_CHOICE_OPENED:"
        + str(selected_index)
        + " | "
        + url
        + " | "
        + title[:180]
        + " | OPEN:"
        + str(opened)
        + " | VERIFY:"
        + str(verify_result)
    )

    if "YOUTUBE_VIDEO_STARTED" not in str(verify_result):
        return "YOUTUBE_CHOICE_OPEN_NOT_CONFIRMED:" + payload

    return payload



def chrome_pause_media():
    """Met en pause le média HTML actif dans la page courante.

    Action universelle NOVA :
    - ne dépend pas de YouTube ;
    - fonctionne avec video/audio ;
    - tente aussi un bouton Pause visible si aucun média direct n'est exploitable.
    """
    js = r"""
    (function() {
        const url = String(location.href || "");
        const title = String(document.title || "");

        function clean(value) {
            return String(value || "")
                .replace(/\s+/g, " ")
                .trim();
        }

        const medias = Array.from(document.querySelectorAll("video,audio"));

        const activeMedia =
            medias.find(m => m && !m.paused && !m.ended) ||
            medias.find(m => m && Number(m.currentTime || 0) > 0) ||
            medias[0];

        if (activeMedia) {
            try {
                if (activeMedia.paused) {
                    return "MEDIA_ALREADY_PAUSED:" + title;
                }

                activeMedia.pause();
                return "MEDIA_PAUSED:" + title;
            } catch (e) {
                return "MEDIA_PAUSE_ERROR:" + String(e);
            }
        }

        const buttons = Array.from(document.querySelectorAll("button,[role='button']"));

        for (const button of buttons) {
            try {
                const label = clean(
                    button.getAttribute("aria-label") ||
                    button.getAttribute("title") ||
                    button.textContent ||
                    ""
                ).toLowerCase();

                if (
                    label.includes("pause") ||
                    label.includes("mettre en pause") ||
                    label.includes("arrêter la lecture") ||
                    label.includes("arreter la lecture")
                ) {
                    button.click();
                    return "MEDIA_PAUSED_BY_BUTTON:" + title;
                }
            } catch (e) {
                continue;
            }
        }

        return "MEDIA_PAUSE_TARGET_NOT_FOUND:" + url;
    })();
    """

    return chrome_execute_js(js)

def chrome_resume_media():
    """Relance le média HTML actif dans la page courante."""
    js = r"""
    (function() {
        const url = String(location.href || "");
        const title = String(document.title || "");

        function clean(value) {
            return String(value || "").replace(/\s+/g, " ").trim();
        }

        const medias = Array.from(document.querySelectorAll("video,audio"));

        const activeMedia =
            medias.find(m => m && m.paused && !m.ended && Number(m.currentTime || 0) > 0) ||
            medias.find(m => m && m.paused && !m.ended) ||
            medias.find(m => m && !m.ended) ||
            medias[0];

        if (activeMedia) {
            try {
                if (!activeMedia.paused && !activeMedia.ended) {
                    return "MEDIA_ALREADY_PLAYING:" + title;
                }

                if (activeMedia.ended) {
                    activeMedia.currentTime = 0;
                }

                const playResult = activeMedia.play();

                return "MEDIA_PLAY_REQUESTED:" + title;
            } catch (e) {
                return "MEDIA_PLAY_ERROR:" + String(e);
            }
        }

        const buttons = Array.from(document.querySelectorAll("button,[role='button']"));

        for (const button of buttons) {
            try {
                const label = clean(
                    button.getAttribute("aria-label") ||
                    button.getAttribute("title") ||
                    button.textContent ||
                    ""
                ).toLowerCase();

                if (
                    label.includes("lire") ||
                    label.includes("play") ||
                    label.includes("reprendre") ||
                    label.includes("reprendre la lecture") ||
                    label.includes("redémarrer") ||
                    label.includes("redemarrer") ||
                    label.includes("recommencer") ||
                    label.includes("resume") ||
                    label.includes("restart")
                ) {
                    button.click();
                    return "MEDIA_PLAY_REQUESTED_BY_BUTTON:" + title;
                }
            } catch (e) {
                continue;
            }
        }

        return "MEDIA_PLAY_TARGET_NOT_FOUND:" + url;
    })();
    """

    return chrome_execute_js(js)


def chrome_resume_media_and_observe(limit=24):
    """Relance le média puis observe à nouveau l'interface visible."""
    import json
    import time

    resume_result = str(chrome_resume_media())
    time.sleep(1)

    try:
        list_raw = chrome_list_visible_ui_choices(
            context="after_resume_media",
            timeout=8,
            limit=limit,
            session_guard=False
        )
    except Exception as e:
        list_raw = json.dumps({
            "status": "UI_CHOICES_ERROR",
            "error": str(e)
        }, ensure_ascii=False)

    try:
        list_data = json.loads(str(list_raw))
    except Exception:
        list_data = {
            "status": "UI_CHOICES_PARSE_ERROR",
            "raw": str(list_raw)[:1000]
        }

    return json.dumps({
        "status": "MEDIA_RESUME_AND_OBSERVED",
        "resume_result": resume_result,
        "list_data": list_data
    }, ensure_ascii=False)


def chrome_pause_youtube_video():
    """Compatibilité ancienne : l'ancien nom YouTube utilise maintenant la pause média générique."""
    result = str(chrome_pause_media())

    if result.startswith("MEDIA_PAUSED_BY_BUTTON:"):
        return "YOUTUBE_VIDEO_PAUSED_BY_BUTTON:" + result.split(":", 1)[1]

    if result.startswith("MEDIA_PAUSED:"):
        return "YOUTUBE_VIDEO_PAUSED:" + result.split(":", 1)[1]

    if result.startswith("MEDIA_ALREADY_PAUSED:"):
        return "YOUTUBE_VIDEO_NOT_PLAYING:" + result.split(":", 1)[1]

    if result.startswith("MEDIA_PAUSE_TARGET_NOT_FOUND:"):
        return "YOUTUBE_VIDEO_PAUSE_TARGET_NOT_FOUND:" + result.split(":", 1)[1]

    if result.startswith("MEDIA_PAUSE_ERROR:"):
        return "YOUTUBE_VIDEO_PAUSE_ERROR:" + result.split(":", 1)[1]

    return result

