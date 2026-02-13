#!/bin/sh

# See https://wiki.archlinux.org/title/TeX_Live
pandoc notes/*/*.md -s --toc -f commonmark_x --pdf-engine=xelatex -V mainfont="FreeSerif" -V monofont="NotoSansM Nerd Font Mono" -H preamble.tex -o out.pdf
