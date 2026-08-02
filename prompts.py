from __future__ import annotations

CAPTION_PROMPT = """
You are the visual librarian for a premium creative workspace.
Analyze the supplied image and return JSON with exactly these fields:
- title: a memorable 2-5 word editorial title, no quotation marks
- caption: one precise sentence describing subject, setting, composition, lighting, mood, colors, and any visible text
- tags: 6-12 lowercase search terms or short phrases
- dominant_colors: 3-5 plain-language color names

Be factual. Do not identify real people. Mention only details visibly supported by the image.
The original filename is: {filename}
""".strip()

EDIT_SYSTEM_PROMPT = """
Edit the supplied source image according to the instruction below.

Non-negotiable preservation rules:
1. Treat the source image as the canonical composition.
2. Change only what the instruction explicitly requests.
3. Preserve identity, pose, proportions, lighting direction, perspective, crop, resolution, and unaffected objects.
4. Make boundaries, shadows, reflections, texture, depth of field, and color spill physically coherent.
5. Do not add captions, labels, watermarks, borders, or UI elements.
6. Return one finished, photorealistic image unless the source is clearly an illustration.

EDIT INSTRUCTION:
{instruction}
""".strip()

EDIT_PRESETS = {
    "Remove background": {
        "icon": "◌",
        "description": "Isolate the main subject on a clean neutral background.",
        "prompt": "Remove the entire background. Preserve the main subject precisely, including fine hair and edge detail. Place it on a clean, softly lit off-white background.",
    },
    "Remove distractions": {
        "icon": "⌫",
        "description": "Clean away secondary objects while preserving the hero subject.",
        "prompt": "Remove all distracting secondary objects and visual clutter. Reconstruct the revealed background naturally. Keep the primary subject unchanged.",
    },
    "Golden hour": {
        "icon": "☼",
        "description": "Shift the scene to warm, cinematic golden-hour light.",
        "prompt": "Change the lighting to natural golden hour with warm low-angle sunlight, soft long shadows, and subtle atmospheric depth. Preserve the scene and subjects.",
    },
    "Studio backdrop": {
        "icon": "▣",
        "description": "Create a refined editorial studio setting.",
        "prompt": "Replace the background with a premium warm-gray studio cyclorama. Add realistic softbox lighting and a subtle contact shadow. Preserve the subject exactly.",
    },
    "Color pop": {
        "icon": "◐",
        "description": "Enhance color while keeping skin and materials natural.",
        "prompt": "Create a tasteful editorial color grade with richer but believable colors, balanced contrast, clean whites, and natural skin tones. Do not change the content.",
    },
    "Social crop": {
        "icon": "□",
        "description": "Recompose as a centered social-ready square.",
        "prompt": "Recompose this image for a polished 1:1 social post. Preserve every important subject, extend the environment naturally where needed, and keep generous visual breathing room.",
    },
}


def normalize_instruction(instruction: str) -> str:
    """Validate and normalize a user-supplied edit instruction."""
    normalized = " ".join(str(instruction).split())
    if not normalized:
        raise ValueError("An edit instruction is required.")
    if len(normalized) > 2000:
        raise ValueError("Edit instructions must be 2,000 characters or fewer.")
    return normalized


def build_edit_prompt(instruction: str) -> str:
    """Wrap a natural-language request in the image-preservation contract."""
    return EDIT_SYSTEM_PROMPT.format(instruction=normalize_instruction(instruction))


def preset_prompt(label: str) -> str:
    """Return a validated prompt for a named quick action."""
    try:
        instruction = EDIT_PRESETS[label]["prompt"]
    except KeyError as exc:
        raise ValueError(f"Unknown edit preset: {label}") from exc
    return build_edit_prompt(instruction)
