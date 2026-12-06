"""Reply composition. Template first; AI is an optional, replaceable polish step
that can never add prices, deadlines or guarantees (see validate_ai)."""
from __future__ import annotations

import re

from .models import SERVICE_LABELS, Contact

DEFAULT_TEMPLATE = (
    "{greeting} Увидел ваш запрос {task}. Этим и занимаюсь{portfolio_part}. "
    "Если актуально, расскажите пару деталей — подскажу, как лучше сделать.{signature}"
)

TASK_DATIVE = {
    "logo": "логотипу", "branding": "брендингу", "web": "сайту",
    "presentation": "презентации", "ads": "рекламным материалам",
    "social": "дизайну для соцсетей", "marketing": "маркетингу",
    "packaging": "упаковке", "design": "дизайну", "ai": "нейросетям",
    "automation": "автоматизации", "tools": "разработке",
}


def compose(profile, services: list[str], contact: Contact | None = None) -> str:
    keys = [k for k in services if k != "design"] or list(services)
    parts = [TASK_DATIVE[k] for k in keys[:2] if k in TASK_DATIVE]
    task = "по " + " и ".join(parts) if parts else "по дизайну"
    url = (profile.portfolio_url or "").strip()
    tpl = (profile.template or "").strip() or DEFAULT_TEMPLATE
    out = (tpl.replace("{greeting}", "Здравствуйте!")
              .replace("{task}", task)
              .replace("{portfolio_part}", f", примеры работ: {url}" if url else "")
              .replace("{portfolio}", url)
              .replace("{signature}", f"\n{profile.name.strip()}" if profile.name.strip() else "")
              .replace("{name}", profile.name.strip()))
    out = re.sub(r"[ \t]+", " ", out)
    out = re.sub(r" +([,.!?])", r"\1", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


_FORBIDDEN_AI = re.compile(
    r"\d+\s*(?:₽|руб|р(?![а-яa-z])|\$|€|к(?![а-яa-z])|тыс)|гарант|стоимост|\bцен[аыуе]\b|скидк|"
    r"за\s+\d+\s*(?:дн|час|недел)|в\s+течение|срок|опыт\s+\d+|\d+\s+лет", re.I | re.U)


def validate_ai(text: str) -> bool:
    """AI output must be short and must not invent prices, terms or achievements."""
    t = (text or "").strip()
    return 20 <= len(t) <= 700 and not _FORBIDDEN_AI.search(t)


class OpenAICompatRefiner:
    """Optional. Any OpenAI-compatible /chat/completions endpoint. Off by default.
    The lead text is sent to the provider you configure — the UI says so."""

    SYSTEM = (
        "Ты редактор коротких деловых сообщений на русском. Перепиши черновик отклика так, "
        "чтобы он звучал живо и по делу, учитывал задачу заказчика и был не длиннее 450 символов. "
        "Строго запрещено: цены, сроки, гарантии, выдуманные достижения, перечисление программ, "
        "канцелярит. Сохрани ссылку на портфолио, если она есть. Верни только текст сообщения."
    )

    def __init__(self, base_url: str, model: str, api_key: str, timeout: float = 8.0):
        self.base_url, self.model, self.api_key, self.timeout = base_url.rstrip("/"), model, api_key, timeout

    async def refine(self, lead_text: str, draft: str) -> str:
        import aiohttp  # imported lazily: tests and rules-only mode do not need it

        body = {"model": self.model, "temperature": 0.4, "max_tokens": 300, "messages": [
            {"role": "system", "content": self.SYSTEM},
            {"role": "user", "content": f"Заявка:\n{lead_text[:1500]}\n\nЧерновик:\n{draft}"}]}
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        t = aiohttp.ClientTimeout(total=self.timeout)
        async with aiohttp.ClientSession(timeout=t) as s:
            async with s.post(f"{self.base_url}/chat/completions", json=body, headers=headers) as r:
                r.raise_for_status()
                data = await r.json()
        return data["choices"][0]["message"]["content"].strip()
