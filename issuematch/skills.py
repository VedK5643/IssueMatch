import re
import unicodedata
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader


aliases = {}
for line in Path(__file__).with_name("skills.txt").read_text(encoding="utf-8").splitlines():
    names = line.split("|")
    for name in names:
        aliases[name.lower()] = names[0]

skills = sorted(set(aliases.values()), key=str.lower)
terms = sorted(aliases, key=len, reverse=True)
pattern = "|".join(re.escape(term) for term in terms)
pattern = re.compile(r"(?<![\w+#])(" + pattern + r")(?![\w+#])", re.I)


def extract_skills(text):
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"(?i)\bC\+\+(?:98|03|11|14|17|20|23|26)\b", "C++", text)
    text = text.replace("‑", "-").replace("–", "-")
    text = re.sub(r"(?i)(https?://|www\.|github\.com/|linkedin\.com/)\S+|\S+@\S+", " ", text)
    text = re.sub(r"[ \t]+", " ", text)
    found = set()
    listed = {s.strip() for s in re.split(r"[,;|\n]", text)}
    for match in pattern.finditer(text):
        word = match.group()
        skill = aliases.get(word.lower())
        if not skill:
            continue
        if word.lower() in ["c", "r", "go", "ts", "ml", "qa", "spring"]:
            if word != skill and not word.isupper() and word not in listed:
                continue
        if skill == "React" and text[match.end():].lower().startswith(" to "):
            continue
        if word == "Go" and re.match(r"\s+(to|for|through|back|into|ahead|on)\b", text[match.end():], re.I):
            continue
        found.add(skill)
    return sorted(found, key=str.lower)


def read_upload(content, extension):
    if extension == "pdf":
        if not content.startswith(b"%PDF-"):
            raise ValueError("Choose a text PDF.")
        try:
            pdf = PdfReader(BytesIO(content))
            if pdf.is_encrypted or not 1 <= len(pdf.pages) <= 5:
                raise ValueError
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)
            if not text.strip():
                raise ValueError
            return text
        except Exception:
            raise ValueError("Use an unlocked text PDF of up to five pages, or paste your skills.")
    if extension not in ["txt", "md", "csv"] or b"\x00" in content or content.startswith(b"%PDF-"):
        raise ValueError("Choose a PDF, TXT, CSV or Markdown file.")
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("Save the list as UTF-8 or paste your skills.")
