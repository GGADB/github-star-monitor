from googletrans import Translator

_translator = Translator()

CATEGORY_KEYWORDS = {
    "AI/LLM": [
        "ai", "llm", "gpt", "claude", "openai", "anthropic", "machine learning",
        "deep learning", "neural", "transformer", "bert", "diffusion", "generative",
        "chatbot", "agent", "copilot", "rag", "embedding", "fine-tune", "fine-tuning",
        "prompt", "inference", "model", "langchain", "llamaindex", "ollama",
        "huggingface", "stable diffusion", "midjourney", "dall-e", "whisper",
        "speech", "nlp", "natural language", "computer vision", "cv", "ml",
        "tensorflow", "pytorch", "keras", "skill", "mcp", "cursor", "codex",
    ],
    "Web/前端": [
        "react", "vue", "angular", "svelte", "nextjs", "next.js", "nuxt",
        "frontend", "front-end", "css", "tailwind", "html", "javascript",
        "typescript", "webpack", "vite", "astro", "remix", "deno", "bun",
        "web", "browser", "dom", "spa", "pwa", "component", "ui", "ux",
    ],
    "后端/基础设施": [
        "api", "server", "backend", "microservice", "graphql", "rest",
        "database", "sql", "nosql", "postgres", "mysql", "redis", "mongo",
        "docker", "kubernetes", "k8s", "devops", "ci/cd", "nginx", "cloud",
        "aws", "gcp", "azure", "serverless", "lambda", "infrastructure",
        "terraform", "ansible", "helm", "grpc", "websocket",
    ],
    "区块链/Web3": [
        "blockchain", "crypto", "bitcoin", "ethereum", "eth", "solana",
        "defi", "nft", "web3", "smart contract", "solidity", "wallet",
        "token", "dao", "dapp", "chain", "consensus", "mining", "staking",
    ],
    "移动开发": [
        "android", "ios", "flutter", "react native", "swift", "kotlin",
        "mobile", "app", "iphone", "ipad", "cross-platform", "expo",
        "react-native", "native", "xamarin",
    ],
    "游戏开发": [
        "game", "unity", "unreal", "godot", "gamedev", "game engine",
        "3d", "2d", "render", "shader", "physics", "sprite", "pixel",
        "roguelike", "rpg", "fps", "multiplayer",
    ],
    "安全": [
        "security", "vulnerability", "exploit", "pentest", "cybersecurity",
        "malware", "encryption", "authentication", "authorization", "firewall",
        "audit", "threat", "attack", "defense", "siem", "ids", "ips",
        "zero-day", "cve", "owasp",
    ],
    "数据/分析": [
        "data", "analytics", "visualization", "chart", "graph", "dashboard",
        "etl", "pipeline", "bigdata", "spark", "hadoop", "pandas", "numpy",
        "jupyter", "notebook", "bi", "report", "metrics", "telemetry",
    ],
    "开发者工具": [
        "cli", "terminal", "editor", "ide", "git", "github", "gitlab",
        "lint", "format", "debug", "test", "benchmark", "profiler",
        "code", "coding", "developer", "devtool", "tool", "utility",
        "extension", "plugin", "addon", "sdk", "framework", "library",
    ],
    "文档/知识管理": [
        "docs", "documentation", "wiki", "knowledge", "note", "markdown",
        "obsidian", "notion", "logseq", "book", "tutorial", "learning",
        "education", "course", "cms", "blog",
    ],
    "多媒体": [
        "video", "audio", "image", "photo", "media", "stream", "player",
        "ffmpeg", "camera", "recording", "edit", "subtitle", "music",
        "podcast", "youtube", "animation", "gif",
    ],
    "自动化/RPA": [
        "automation", "rpa", "workflow", "pipeline", "cron", "scheduler",
        "bot", "scrape", "crawler", "spider", "selenium", "playwright",
        "puppeteer", "monitor", "alert", "notification",
    ],
}


def classify_repo(description: str, language: str, name: str) -> str:
    text = f"{description} {name}".lower()
    scores = {}
    for cat, keywords in CATEGORY_KEYWORDS.items():
        score = 0
        for kw in keywords:
            if kw in text:
                score += 1
        if score > 0:
            scores[cat] = score
    if not scores:
        if language:
            lang_map = {
                "Python": "AI/LLM", "JavaScript": "Web/前端", "TypeScript": "Web/前端",
                "Java": "后端/基础设施", "Go": "后端/基础设施", "Rust": "后端/基础设施",
                "C++": "开发者工具", "C": "开发者工具", "C#": "游戏开发",
                "Swift": "移动开发", "Kotlin": "移动开发", "Dart": "移动开发",
                "Ruby": "Web/前端", "PHP": "Web/前端",
            }
            return lang_map.get(language, "其他")
        return "其他"
    return max(scores, key=scores.get)


def translate_text(text: str, dest: str = "zh-cn") -> str:
    if not text or not text.strip():
        return ""
    try:
        result = _translator.translate(text, dest=dest)
        return result.text
    except Exception:
        return text


_cache = {}


def translate_cached(text: str) -> str:
    if not text:
        return ""
    if text in _cache:
        return _cache[text]
    result = translate_text(text)
    _cache[text] = result
    return result
