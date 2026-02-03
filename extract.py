from pypdf import PdfReader
from os.path import exists
import json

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


    if font_dict is None: return _handle_normal_text()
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
        if ch is None or sec is None or not texts: return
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



def main():
    print()
    chapters = gen_or_create_pages()
    for k in chapters.keys():
        print(f"{k}: \n\t{'\n\t'.join(chapters[k].keys())}")




if __name__ == "__main__":
    main()
