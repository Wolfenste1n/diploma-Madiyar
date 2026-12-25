# Thesis text (explanatory note) in LaTeX

Draft basis of the explanatory note. The author rewrites it in his own words. Pages now: 72 in total, main text (Introduction to Conclusion) pages 9-53 = 45 pages; the guidelines recommend 40-50 without appendices.

## Files

| File | Content |
|---|---|
| `main.tex` | order of the parts |
| `preamble.tex` | page, fonts, headings, tables, code, bibliography, the marks `\todoM` |
| `numbers.tex` | numbers of the checks that still change (tests, coverage, first reply, load). Change them only here |
| `chapters/` | one file for each part |
| `figures/` | diagrams (TikZ) and two mock-ups. The full diagrams are in `../diagrams/` |
| `references.bib` | sources; the count and the share of internet sources are in the comment at the top |

## How to build

**Locally** (TeX Live 2023 or newer with XeLaTeX, biber and latexmk):

```
latexmk -xelatex -outdir=build main.tex
```

**In a container** (Debian with `texlive-xetex texlive-latex-extra texlive-lang-cyrillic texlive-bibtex-extra texlive-fonts-recommended biber latexmk fonts-liberation2`, image name `thesis-tex`), from this folder:

```
docker run --rm --network none -u $(id -u):$(id -g) -e HOME=/tmp -v "$PWD":/w -w /w thesis-tex \
  latexmk -xelatex -interaction=nonstopmode -outdir=build main.tex
```

**In Overleaf:** upload the folder without `build/`, Menu -> Compiler: XeLaTeX, Main document: `main.tex`. biber runs by itself.

The font is Times New Roman 14 pt. If it is not installed, Liberation Serif with the same widths is used, so the pages stay the same.

## What the author has to fill in

14 yellow marks. The list is written into `build/main.tdm` at every build. When a mark is done, delete the whole `\todoM{...}`.

| Page | Mark |
|---|---|
| 1 | вставить титульный лист по шаблону университета. Эта страница только занимает его место: подписи, номер приказа, протокол и даты берутся из шаблона и документов кафедры. |
| 2 | проверить казахский текст аннотации (носитель языка), затем убрать эту отметку |
| 9 | подтверждение участия RUKUS: форма и дата (в анкетах 14 и 16 декабря оба представителя разрешили назвать компанию); есть ли письмо или договор, на который можно сослаться |
| 12 | если замер базовой линии у RUKUS проведён: период, число обращений, медиана времени первого ответа, доля без записи в CRM; если нет — оставить предложение выше |
| 14 | поиск в Scopus и Web of Science через доступ университета (строки запросов готовы в docs/30, раздел 30.9): дата, число найденных, новые работы |
| 20 | даты и итоги встреч с руководителем после 9 ноября, какие решения изменили проект (docs/11) |
| 22 | какой ответ RUKUS считать верным, где два представителя расходятся (случаи 2, 6, 7, 9 и порог суммы), и дата подтверждения |
| 31 | согласован ли текст согласия с RUKUS и юристом (дата, кто); ответ Bitrix24 о месте хранения данных |
| 33 | причина паузы в разработке 25.10–07.12 (впиши сам; в репозитории и трекере её нет) |
| 35 | вставить снимки живого диалога в Telegram и карточки сделки в тестовом Bitrix24 (выдуманный клиент), с номером рисунка и ссылкой в тексте |
| 43 | личный вклад своими словами: какие части спроектировал и написал сам, что было самым трудным, какие готовые компоненты использовал (таблица зависимостей есть в docs/14) |
| 50 | что из этого сделано к защите; если был реальный пилот: даты, число диалогов, согласие, результат; отзыв менеджера RUKUS и руководителя |
| 53 | личный вклад и главный вывод своими словами: что получилось, что бы сделал иначе |
| 53 | выводы своими словами (3–5 предложений): что показал проект и где его границы |

## Before submission

- Put in the approved title page of the university instead of `chapters/00-title.tex`.
- Compare `numbers.tex` with `docs/16`, `docs/21` and `docs/27` after the last run of the checks.
- After a new evaluation run change Chapter 4, the Conclusion and all three abstracts.
- Check every source yourself and count the internet sources again (comment in `references.bib`).
