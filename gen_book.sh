#!/bin/sh

# See https://wiki.archlinux.org/title/TeX_Live
pandoc notes/*/*.md -s --mathjax --toc -f commonmark_x -o out.pdf
