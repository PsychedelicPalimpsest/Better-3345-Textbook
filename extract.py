# Note: Designed for https://people.math.osu.edu/joshua.1/Math3345/TextbookAutumn2022.pdf


from os.path import dirname, exists, join
import os
import json
import sys
from concurrent.futures import ThreadPoolExecutor

from pypdf import PdfReader
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()


NOTEGEN_SYS = open("system_prompts/notegen.md", "r").read()


CHAPTER_FONTNAME = "/GYDSLO+CMBX12"
SECTION_FONTNAME = "/GSDUBT+CMBX10"


curr_text = []
curr_section = None
curr_chapter = None


def visitor(on_section, text, curr_matrix, text_matrix, font_dict, font_size):
    *_, x, y = text_matrix
    global curr_text, curr_section, curr_chapter

    def _handle_normal_text():
        curr_text.append(text)

    if font_dict is None:
        return _handle_normal_text()
    # print(font_dict["/FontDescriptor"]["/StemV"], text)
    font = font_dict["/FontDescriptor"]["/FontName"]
    if CHAPTER_FONTNAME == font and text.startswith("Chapter"):
        on_section(curr_chapter, curr_section, curr_text)
        curr_section = None
        curr_text = []
        curr_chapter = text
    elif SECTION_FONTNAME == font and text.startswith("Section"):
        if curr_section:
            on_section(curr_chapter, curr_section, curr_text)
        curr_text = []
        curr_section = text
    else:
        return _handle_normal_text()


def gen_or_create_pages():
    r = PdfReader("TextbookAutumn2022.pdf")

    if exists("pages.json"):
        return json.load(open("pages.json"))

    chapters = {}

    def on_section(ch, sec, texts):
        if ch is None or sec is None or not texts:
            return
        ch = ch.strip()
        sec = sec.strip()

        chap = chapters.get(ch, {})
        assert not sec in chap
        chap[sec] = texts
        chapters[ch] = chap

    for pg in r.pages[6:]:
        pg.extract_text(visitor_text=lambda *args: visitor(on_section, *args))
    on_section(curr_chapter, curr_section, curr_text)
    with open("pages.json", "w") as f:
        json.dump(chapters, f)
    return chapters


def summerize_chaper(client: genai.Client, chapter_name, section_name, contents):
    contents = " ".join(contents).strip()
    response = client.models.generate_content(
        model="gemini-2.5-flash-lite",
        config=types.GenerateContentConfig(
            system_instruction=NOTEGEN_SYS,
            thinking_config=types.ThinkingConfig(include_thoughts=True),
        ),
        contents=f"{chapter_name} - {section_name}\n\n{contents}",
    )
    return response.text


def summerize_runner(client: genai.Client, chapter_name, section_name, contents):
    path = join("notes", chapter_name, section_name + ".md")
    if exists(path):
        return

    print("Generating:", chapter_name, "-", section_name, file=sys.stderr)
    os.makedirs(dirname(path), exist_ok=True)

    cont = summerize_chaper(client, chapter_name, section_name, contents)
    if cont:
        with open(path, "w") as f:
            f.write(cont)
    else:
        print("No content returned for:", chapter_name, "-", section_name, file=sys.stderr)


def summerize_book(client):
    chapters = gen_or_create_pages()
    with ThreadPoolExecutor(max_workers=8) as exec:
        for chap in chapters.keys():
            for sec in chapters[chap].keys():
                exec.submit(
                    summerize_runner, client, chap, sec, " ".join(chapters[chap][sec])
                )


ANKI_SYS = open("system_prompts/anki.md", "r").read()


def generate_anki_cards(client: genai.Client, chapter_name, section_name, contents):
    contents = " ".join(contents).strip()
    response = client.models.generate_content(
        model="gemini-2.5-flash-lite",
        config=types.GenerateContentConfig(
            system_instruction=ANKI_SYS,
        ),
        contents=f"{chapter_name} - {section_name}\n\n{contents}",
    )
    return response.text


def anki_runner(client: genai.Client, chapter_name, section_name, contents):
    path = join("anki_decks", chapter_name, section_name + ".csv")
    if exists(path):
        return

    print("Generating Anki Deck:", chapter_name, "-", section_name, file=sys.stderr)
    os.makedirs(dirname(path), exist_ok=True)

    cont = generate_anki_cards(client, chapter_name, section_name, contents)
    if cont:
        with open(path, "w") as f:
            f.write(cont)
    else:
        print("No content returned for:", chapter_name, "-", section_name, file=sys.stderr)


def generate_anki_book(client):
    chapters = gen_or_create_pages()
    with ThreadPoolExecutor(max_workers=8) as exec:
        for chap in chapters.keys():
            for sec in chapters[chap].keys():
                exec.submit(
                    anki_runner, client, chap, sec, " ".join(chapters[chap][sec])
                )


def main():
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

    args = sys.argv[1:]
    if not args:
        args = ["notes"]

    if "notes" in args or "all" in args:
        summerize_book(client)
    if "anki" in args or "all" in args:
        generate_anki_book(client)



if __name__ == "__main__":
    main()
