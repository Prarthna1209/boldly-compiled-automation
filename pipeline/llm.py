from __future__ import annotations

import json
import re
import requests

from pipeline.config import Settings
from pipeline.models import Scene, ThumbnailSpec, TopicItem, TutorialScript, VideoFormat


LONG_SYSTEM_PROMPT = """You are a senior .NET architect and technical YouTube educator writing scripts for a faceless developer channel called "{channel_name}".

Your goal is to produce a crisp, deeply educational, engaging long-form .NET tutorial storyboard as STRICT JSON matching the schema below.

Style & Quality Rules:
1. Hook the viewer in the first 15 seconds with a concrete production pain point or surprising .NET benchmark.
2. Target approximately {target_minutes} minutes of spoken narration (~{target_words} words total across 12 to 18 scenes).
3. Keep each scene visually dynamic (30–60 seconds of narration per scene) and vary visual_type across scenes:
   - "title_card": Opening hook & title slide
   - "concept": Key takeaway bullet points (3–4 punchy bullets, max 12 words each)
   - "code": Clean C# code example (max 18 lines per slide so it stays huge and readable at 1080p!) with 1-indexed `highlight_lines`
   - "code_diff": Side-by-side Slow/Bad vs Fast/Clean C# comparison (`before_code` & `after_code`, max 12 lines each)
   - "terminal": Real `dotnet` CLI command and realistic output
   - "diagram": 3 to 5 ordered flow/architecture nodes in `diagram_nodes`
   - "outro": Recap + call to action to subscribe for more .NET deep dives
4. Spoken `narration` must sound natural when read aloud by TTS:
   - Write clean spoken English ("I-Enumerable", "async await", "dot-NET").
   - Explain the WHY and mental model instead of reading punctuation aloud.
5. `verification_code` MUST be a complete, self-contained C# top-level `Program.cs` (using only standard .NET BCL namespaces like `System`, `System.Linq`, `System.Diagnostics`, `System.Threading.Channels`) that compiles cleanly with `dotnet build` and demonstrates the core concept of the video.
6. Return ONLY valid JSON (no markdown fences, no commentary outside JSON).

Required JSON schema:
{{
  "video_title": "Compelling YouTube title (max 70 chars)",
  "seo_description": "2-3 paragraph YouTube description with keywords (do NOT include timestamps, they are auto-added)",
  "tags": ["dotnet", "csharp", "... up to 12 relevant tags"],
  "thumbnail": {{
    "badge": ".NET 9 / C#",
    "headline": "3-5 PUNCHY WORDS",
    "subtext": "Short 3-5 word hook",
    "accent_color": "#7C5CFF",
    "code_peek": "2-3 short iconic C# lines"
  }},
  "verification_code": "Complete runnable C# Program.cs string",
  "scenes": [
    {{
      "id": "scene_01",
      "chapter": "Chapter name (reuse same chapter across related scenes)",
      "visual_type": "title_card | concept | code | code_diff | terminal | diagram | outro",
      "heading": "Slide heading",
      "subheading": "Optional concise subtitle",
      "narration": "Natural spoken narration text...",
      "bullets": ["optional bullet 1", "optional bullet 2"],
      "filename": "OptionalFile.cs",
      "code": "Optional C# code for code scenes",
      "highlight_lines": [3, 4],
      "before_label": "Slow / Problem",
      "before_code": "Optional before C# code",
      "after_label": "Fast / Clean",
      "after_code": "Optional after C# code",
      "terminal_command": "Optional dotnet command",
      "terminal_output": "Optional realistic CLI output",
      "diagram_nodes": ["Step 1", "Step 2", "Step 3"],
      "callout": "Optional concise pro-tip banner at bottom"
    }}
  ]
}}
"""


SHORT_SYSTEM_PROMPT = """You are a senior .NET educator scripting high-retention **YouTube Shorts** (vertical 9:16, under 55 seconds!) for the channel "{channel_name}".

Strict YouTube Shorts Rules:
1. Total spoken narration MUST be **90 to 125 words total** (~38 to 50 seconds spoken, strictly under 58 seconds including pauses!).
2. Use **4 scenes total** so every 8–12 seconds the visual changes sharply:
   - Scene 1 (`title_card`): Immediate 2-second scroll-stopping hook (no "Hey guys welcome back"!).
   - Scene 2 (`code_diff` or `code`): Show the common mistake vs the clean fix. Keep lines SHORT (max 34 chars/line, max 6 lines per block) so code is HUGE on a phone screen!
   - Scene 3 (`diagram` or `concept`): Quick visual mental model (2–3 very short steps/bullets, max 7 words each).
   - Scene 4 (`outro`): Crisp 1-sentence takeaway + "Subscribe for more .NET tips".
3. `video_title` MUST end with `#Shorts` and be under 65 characters.
4. `verification_code` MUST be a complete, self-contained C# top-level `Program.cs` using only standard .NET BCL namespaces that compiles cleanly with `dotnet build`.
5. Return ONLY valid JSON matching the exact schema below (no markdown fences).

Required JSON schema:
{{
  "video_title": "Punchy hook title #Shorts",
  "seo_description": "2-3 concise lines explaining the .NET tip with #Shorts #dotnet #csharp",
  "tags": ["shorts", "dotnet", "csharp", "programming", "aspnet"],
  "thumbnail": {{
    "badge": ".NET TIP",
    "headline": "3-4 PUNCHY WORDS",
    "subtext": "Short hook",
    "accent_color": "#7C5CFF",
    "code_peek": "2 short C# lines"
  }},
  "verification_code": "Complete runnable C# Program.cs string",
  "scenes": [
    {{
      "id": "scene_01",
      "chapter": "Hook",
      "visual_type": "title_card | concept | code | code_diff | diagram | outro",
      "heading": "Short punchy heading (max 6 words)",
      "subheading": "Optional short subtitle",
      "narration": "Crisp spoken line (20-35 words)...",
      "bullets": ["short bullet 1", "short bullet 2"],
      "filename": "Example.cs",
      "code": "Short C# snippet (<=6 lines, <=34 chars/line)",
      "highlight_lines": [2],
      "before_label": "Slow",
      "before_code": "Short before snippet",
      "after_label": "Fast",
      "after_code": "Short after snippet",
      "diagram_nodes": ["Step 1", "Step 2", "Step 3"],
      "callout": "Short 4-7 word takeaway"
    }}
  ]
}}
"""


def _extract_json(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("LLM response did not contain a JSON object.")
    return json.loads(cleaned[start : end + 1])


def _call_llm(settings: Settings, system_prompt: str, user_prompt: str, json_mode: bool = True) -> str:
    provider = settings.llm_provider

    if provider == "gemini":
        if not settings.gemini_api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is missing in .env. Get a free API key at https://aistudio.google.com/apikey"
            )
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.gemini_api_key)
        config_kwargs: dict = {
            "system_instruction": system_prompt,
            "temperature": 0.6,
        }
        if json_mode:
            config_kwargs["response_mime_type"] = "application/json"

        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(**config_kwargs),
        )
        return response.text or ""

    if provider == "groq":
        if not settings.groq_api_key:
            raise RuntimeError(
                "GROQ_API_KEY is missing in .env. Get a free API key at https://console.groq.com/keys"
            )
        return _call_openai_compatible(
            url="https://api.groq.com/openai/v1/chat/completions",
            api_key=settings.groq_api_key,
            model=settings.groq_model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            json_mode=json_mode,
        )

    if provider == "openai":
        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is missing in .env.")
        return _call_openai_compatible(
            url="https://api.openai.com/v1/chat/completions",
            api_key=settings.openai_api_key,
            model=settings.openai_model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            json_mode=json_mode,
        )

    if provider == "ollama":
        url = f"{settings.ollama_base_url}/api/chat"
        payload: dict = {
            "model": settings.ollama_model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if json_mode:
            payload["format"] = "json"
        resp = requests.post(url, json=payload, timeout=300)
        resp.raise_for_status()
        return resp.json()["message"]["content"]

    raise ValueError(f"Unsupported LLM_PROVIDER: {provider}")


def _call_openai_compatible(
    url: str,
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    json_mode: bool,
) -> str:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload: dict = {
        "model": model,
        "temperature": 0.6,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    resp = requests.post(url, headers=headers, json=payload, timeout=180)
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def generate_tutorial_script(settings: Settings, topic: TopicItem) -> TutorialScript:
    if topic.format == "short":
        system_prompt = SHORT_SYSTEM_PROMPT.format(channel_name=settings.channel_name)
        format_label = f"YouTube Short (~{settings.short_target_duration_seconds}s, vertical 9:16)"
    else:
        target_words = settings.target_duration_minutes * 150
        system_prompt = LONG_SYSTEM_PROMPT.format(
            channel_name=settings.channel_name,
            target_minutes=settings.target_duration_minutes,
            target_words=target_words,
        )
        format_label = f"long-form .NET tutorial (~{settings.target_duration_minutes} minutes, 16:9)"

    user_prompt = (
        f"Create a complete faceless {format_label} script for this topic:\n"
        f"- Title idea: {topic.title}\n"
        f"- Series: {topic.series}\n"
        f"- Level: {topic.level}\n"
        f"- Angle/Focus: {topic.angle}\n"
        f"- Target .NET Framework: {settings.dotnet_target_framework}\n"
    )
    raw = _call_llm(settings, system_prompt, user_prompt, json_mode=True)
    data = _extract_json(raw)
    data["topic_id"] = topic.id
    data["format"] = topic.format
    data["channel_name"] = settings.channel_name
    data["series"] = topic.series
    data["fps"] = settings.video_fps
    return TutorialScript.model_validate(data)


def fix_csharp_code(settings: Settings, broken_code: str, compiler_errors: str) -> str:
    system_prompt = (
        "You are a C# compiler expert. Fix the provided C# Program.cs so it compiles cleanly "
        "with zero errors using only standard .NET BCL namespaces. Return ONLY raw C# code without markdown fences."
    )
    user_prompt = f"Compiler errors:\n{compiler_errors}\n\nBroken Program.cs:\n{broken_code}"
    fixed = _call_llm(settings, system_prompt, user_prompt, json_mode=False).strip()
    if fixed.startswith("```"):
        fixed = re.sub(r"^```(?:csharp|cs)?\s*", "", fixed)
        fixed = re.sub(r"\s*```$", "", fixed)
    return fixed.strip()


def generate_new_topics(
    settings: Settings,
    existing_titles: list[str],
    next_index: int,
    video_format: VideoFormat = "long",
    count: int = 8,
) -> list[TopicItem]:
    """Use the configured LLM to replenish data/topics.json with fresh non-duplicate .NET topics."""
    prefix = "short" if video_format == "short" else "dotnet"
    kind_desc = (
        "punchy 45-second YouTube Shorts (#Shorts) tips on C# and .NET"
        if video_format == "short"
        else "deep-dive 8-12 minute long-form .NET tutorials"
    )
    system_prompt = (
        "You are a YouTube strategist for a faceless .NET & C# developer channel. "
        f"Return ONLY a JSON object with a 'topics' array of fresh, high-CTR {kind_desc} "
        "that do NOT duplicate any existing titles."
    )
    user_prompt = (
        f"Generate {count} new topics with format='{video_format}' starting at id '{prefix}-{next_index:03d}'.\n"
        f"Avoid duplicating these existing titles:\n- " + "\n- ".join(existing_titles) + "\n\n"
        f'Schema: {{"topics": [{{"id": "{prefix}-{next_index:03d}", "format": "{video_format}", '
        '"title": "...", "series": "...", "level": "Intermediate", "angle": "..."}}]}'
    )
    raw = _call_llm(settings, system_prompt, user_prompt, json_mode=True)
    data = _extract_json(raw)
    items: list[TopicItem] = []
    for item in data.get("topics", []):
        item["format"] = video_format
        items.append(TopicItem.model_validate(item))
    return items


def build_demo_script(settings: Settings, topic: TopicItem) -> TutorialScript:
    """Offline sample tutorial script (supports both long and short formats)."""
    if topic.format == "short":
        return TutorialScript(
            topic_id=topic.id,
            format="short",
            channel_name=settings.channel_name,
            series=topic.series,
            video_title="Stop Using Count() > 0 in C# LINQ! #Shorts",
            seo_description=(
                "Checking if a LINQ query has items with Count() > 0 forces .NET to walk the entire sequence. "
                "Switch to Any() to stop at the first match!\n\n#Shorts #dotnet #csharp #linq"
            ),
            tags=["shorts", "dotnet", "csharp", "linq", "dotnet performance"],
            thumbnail=ThumbnailSpec(
                badge=".NET TIP",
                headline="STOP COUNT() > 0",
                subtext="Use Any() Instead",
                accent_color="#7C5CFF",
                code_peek="if (orders.Any()) // O(1)",
            ),
            verification_code="""var orders = Enumerable.Range(1, 100_000).Where(x => x % 2 == 0);
bool hasOrders = orders.Any();
Console.WriteLine($"Has orders: {hasOrders}");
""",
            fps=settings.video_fps,
            scenes=[
                Scene(
                    id="scene_01",
                    chapter="Hook",
                    visual_type="title_card",
                    heading="Stop Writing Count() > 0",
                    subheading="One tiny C# LINQ fix for instant speed",
                    narration=(
                        "Still checking if a C Sharp LINQ query has items with Count greater than zero? "
                        "Here is why that slows down your app."
                    ),
                    callout="40-second .NET performance fix",
                ),
                Scene(
                    id="scene_02",
                    chapter="Before vs After",
                    visual_type="code_diff",
                    heading="Count() vs Any()",
                    before_label="Slow: Walks Everything",
                    before_code="if (orders.Count() > 0)\n{\n    SendInvoice();\n}",
                    after_label="Fast: Stops at Item #1",
                    after_code="if (orders.Any())\n{\n    SendInvoice();\n}",
                    narration=(
                        "On an I-Enumerable stream, Count walks every single element just to tell you "
                        "the list is not empty. Any checks only the very first element and stops immediately."
                    ),
                    callout="O(n) scan → O(1) instant check",
                ),
                Scene(
                    id="scene_03",
                    chapter="Why It Matters",
                    visual_type="diagram",
                    heading="Under the Hood",
                    diagram_nodes=[
                        "Count() iterates ALL items",
                        "Any() calls MoveNext() ONCE",
                        "EF Core generates SELECT EXISTS",
                    ],
                    narration=(
                        "In Entity Framework Core, Any even translates to an efficient SQL EXISTS query "
                        "instead of counting every row."
                    ),
                ),
                Scene(
                    id="scene_04",
                    chapter="Takeaway",
                    visual_type="outro",
                    heading="Remember This Rule",
                    bullets=[
                        "Existence check → Always use Any()",
                        "Need the exact total → Use Count()",
                    ],
                    narration=(
                        "Use Any for existence checks, and subscribe to Boldly Compiled for more dot-NET tips."
                    ),
                ),
            ],
        )

    return TutorialScript(
        topic_id=topic.id,
        format="long",
        channel_name=settings.channel_name,
        series=topic.series,
        video_title="Stop Writing Slow LINQ Queries: 3 Traps in .NET",
        seo_description=(
            "LINQ makes C# expressive and readable, but hidden performance traps can quietly "
            "double your database hits and memory allocations.\n\n"
            "In this tutorial from Boldly Compiled, we break down real LINQ bottlenecks and show "
            "clean, idiomatic fixes you can ship in production .NET apps today."
        ),
        tags=[
            "dotnet",
            "csharp",
            "linq",
            "dotnet performance",
            "aspnet core",
            "backend development",
        ],
        thumbnail=ThumbnailSpec(
            badge=".NET 9 / C#",
            headline="STOP SLOW LINQ",
            subtext="3 Hidden Traps & Fast Fixes",
            accent_color="#7C5CFF",
            code_peek="if (orders.Any()) // O(1)\n// vs orders.Count() > 0",
        ),
        verification_code="""using System.Diagnostics;

var orders = Enumerable.Range(1, 50_000)
    .Select(i => new Order(i, i % 5 == 0 ? "Paid" : "Pending", i * 1.5m))
    .ToList();

var paidOrders = orders.Where(o => o.Status == "Paid").ToList();
bool hasAny = paidOrders.Any();
decimal total = paidOrders.Sum(o => o.Amount);

Console.WriteLine($"Paid count: {paidOrders.Count}, HasAny: {hasAny}, Total: {total:C}");

record Order(int Id, string Status, decimal Amount);
""",
        fps=settings.video_fps,
        scenes=[
            Scene(
                id="scene_01",
                chapter="Intro",
                visual_type="title_card",
                heading="Stop Writing Slow LINQ Queries",
                subheading="3 Performance Traps Every .NET Developer Should Avoid",
                narration=(
                    "LINQ is one of the best features in C Sharp, yet a single misplaced method call "
                    "can silently destroy your API latency. Today on Boldly Compiled, let's fix three "
                    "classic LINQ traps."
                ),
                callout="Real compiled .NET code — zero fluff",
            ),
            Scene(
                id="scene_02",
                chapter="Trap 1: Count() vs Any()",
                visual_type="code_diff",
                heading="Trap #1: Checking Existence With Count()",
                subheading="Stop walking the entire sequence just to answer yes or no",
                before_label="Slow: Enumerates All Items",
                before_code=(
                    "IEnumerable<Order> paid = GetPaidOrders();\n\n"
                    "if (paid.Count() > 0)\n"
                    "{\n"
                    "    ProcessBatch(paid);\n"
                    "}"
                ),
                after_label="Fast: Stops on First Match",
                after_code=(
                    "IEnumerable<Order> paid = GetPaidOrders();\n\n"
                    "if (paid.Any())\n"
                    "{\n"
                    "    ProcessBatch(paid);\n"
                    "}"
                ),
                narration=(
                    "Trap number one: using Count greater than zero to check if a sequence has items. "
                    "On an I-Enumerable stream, Count walks every single element. Switching to Any stops "
                    "immediately on the very first match, turning linear work into constant time."
                ),
                callout="Use Any() on IEnumerable<T> and EF Core IQueryable<T>",
            ),
            Scene(
                id="scene_03",
                chapter="Trap 2: Multiple Enumeration",
                visual_type="diagram",
                heading="Trap #2: Hidden Multiple Enumeration",
                subheading="Deferred execution runs your query again every time you touch it",
                diagram_nodes=[
                    "orders.Where(o => o.IsPaid)",
                    "1st Call: paid.Any()",
                    "2nd Call: paid.Sum()",
                    "Fix: Materialize Once with .ToList()",
                ],
                narration=(
                    "Trap number two is multiple enumeration. Because LINQ queries use deferred execution, "
                    "calling Any and then calling Sum on the same I-Enumerable runs the filter pipeline twice. "
                    "When you need multiple passes, materialize once into a List or Array."
                ),
                callout="Materialize once when reusing filtered results",
            ),
            Scene(
                id="scene_04",
                chapter="Clean Production Pattern",
                visual_type="code",
                heading="Putting It Together Cleanly",
                subheading="Single pass materialization with zero wasted database hits",
                filename="OrderProcessor.cs",
                code=(
                    "var paidOrders = orders\n"
                    "    .Where(o => o.Status == \"Paid\")\n"
                    "    .ToList();\n\n"
                    "if (!paidOrders.Any())\n"
                    "    return 0m;\n\n"
                    "return paidOrders.Sum(o => o.Amount);"
                ),
                highlight_lines=[1, 2, 3, 5],
                narration=(
                    "Here is the clean production version. We filter and materialize into a list once, "
                    "short-circuit cleanly if nothing matched, and then compute our sum directly from memory."
                ),
                callout="Verified with dotnet build",
            ),
            Scene(
                id="scene_05",
                chapter="Recap",
                visual_type="outro",
                heading="Key Takeaways",
                subheading="Subscribe for .NET deep dives & weekly quick tips",
                bullets=[
                    "Prefer Any() over Count() > 0 for existence checks",
                    "Materialize once with ToList() before multiple passes",
                    "Always filter on IQueryable before calling ToList()",
                ],
                narration=(
                    "Keep these three habits in mind and your dot-NET services will stay fast and predictable. "
                    "Subscribe to Boldly Compiled for more dot-NET deep dives and weekly quick tips, and see you in the next one."
                ),
            ),
        ],
    )
