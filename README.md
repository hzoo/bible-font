# Bible Font

A font with a whole Bible inside. Type `John 3:16` at 36 px or larger and the verse appears, with no app, network or script.

![The words "This font knows Luke 2:11 by heart", with the reference opened into the verse](site/share/card.png)

**Try it: https://biblefont.henry.ink**

## Use it

Download [BibleFont.otf](https://biblefont.henry.ink/dist/BibleFont.otf) (about 9 MB) or use `Get font` on the site. For other apps, open the file and install it; [Limits](#limits) says which have been tried.

On a web page:

```css
@font-face {
  font-family: "Bible Font";
  src: url("BibleFont.otf") format("opentype");
}
.verse {
  font-family: "Bible Font";
  font-size: 44px; /* 36px and up opens */
  line-height: 1.3;
}
/* opens at any size */
.open { font-variation-settings: "wdth" 200; }
/* Hebrew and Greek, 36px and up */
.original { font-variation-settings: "LANG" 1; }
.open.original { font-variation-settings: "wdth" 200, "LANG" 1; }
```

| Axis | Range | Effect |
|---|---|---|
| `opsz` | 12 to 144 | Opens from 36. Browsers set it from `font-size` by default |
| `wdth` | 100 to 200 | 150 and up opens at any size |
| `LANG` | 0 to 1 | `BibleFont.otf` only: 1 selects Hebrew and Greek |
| `PAGE` | 0 to 1 | The other files: 1 selects the verse as a block |

## What opens

- One reference, one verse: `John 3:16`, `Jn 3:16`, `rev22:21`. Short names that are also words need a full stop: `Is. 6:8`.
- A range such as `Prov 3:5-6` stays as typed.
- [`references.txt`](font/references.txt) has examples of what opens and what must not.
- A verse that does not exist, such as `John 3:99`, gets a red underline at opening sizes.
- In the two Berean fonts (`BibleFont`, `BibleFontEnglish`), first words plus an ellipsis open a verse: `For God so loved…`. It takes at least four words that only one verse begins with, or all of a shorter verse, at the start of a line or after a full stop, colon or quotation mark. 29,369 of 31,102 verses can be opened this way.

## How it works

1. **Every verse is one glyph,** set ahead of time with its line breaks and reference. Two sets of 31,102 fit under a font's 65,535 glyph limit.
2. **Outlines are shared.** Letters, words and repeated phrases are CFF2 subroutines that the verse glyphs call.
3. **`GSUB` rules read the reference:** book, chapter, then verse. They swap in the verse glyph and hide the other characters. The text underneath is still what you typed.
4. **Variation axes are the switch.** `FeatureVariations` turns those rules on only when `opsz` or `wdth` is high enough. `LANG` or `PAGE` adds a rule that trades the verse for its second drawing.

## Languages

A file has room for only two drawings of every verse, so each translation is its own font. Type the reference in English; the verse and caption come out in the other language. Verse numbers always follow the English Bible; where a printed French, Spanish or Russian Bible counts differently, as in many Russian psalms, its own number is not shown.

| File | Text |
|---|---|
| `BibleFont` | Berean Standard Bible; Hebrew, Aramaic, Greek |
| `BibleFontEnglish`, `BibleFontOriginal` | either half alone |
| `BibleFontSpanish` | Reina-Valera 1909 |
| `BibleFontFrench` | Louis Segond 1910 |
| `BibleFontGerman` | Luther 1912 |
| `BibleFontRussian` | Synodal |
| `BibleFontChinese` | Chinese Union Version 1919, simplified |
| `BibleFontJapanese` | Bungo-yaku (文語訳), Old Testament 1887, New Testament 1917 |
| `BibleFontArabic` | Van Dyck |

All but `BibleFont` also come as `.woff2` (about 3 to 4 MB): [example](https://biblefont.henry.ink/dist/BibleFontSpanish.woff2).

## Build

Needs [uv](https://docs.astral.sh/uv/). `font/check.sh` runs after a build of `BibleFont.otf`, and on a Mac with Xcode or its command line tools it also checks how macOS and Safari's engine draw the font.

    uv run font/build.py          # dist/BibleFont.otf
    uv run font/build.py all      # every font
    uv run font/build.py spanish arabic
    sh font/check.sh              # or: sh font/check.sh all

The first build downloads about 95 MB of sources into `dist/`, and `all` or `check.sh` about 110 MB more. Every source file is pinned by hash, and a fresh clone on the same Mac built byte-identical fonts. `sh site/deploy.sh` publishes the site and uses the `cf` command; put your own account and domain in `site/cloudflare.config.ts` first.

`check.sh` compares what each reference opens with the source text. In `site/`, `try.html` and `scroll.html` need the default build, and `index.html` is blank until you build `all`. `video/video.html` is the launch video, recorded by `node video/video.mjs`, with `short` or `start` for other cuts, and `tall` for a phone-shaped one (Node 22 or later, ffmpeg, and Chrome, Chromium or Helium).

| In `font/` | Holds |
|---|---|
| `sources.py`, `languages.py` | downloads, text cleaning, verse numbering |
| `draw.py`, `grammar.py`, `cff2.py` | setting and packing verses |
| `books.py`, `keys.py`, `build.py` | reference rules, first words, font tables |
| `verify.py`, `verify_letters.py` | checks that do not use the build's layout code |

## Limits

**Layout**
- A verse fits the height of its line, so its type is small: about a quarter to two fifths of the font size, smaller in Arabic.
- Use line height 1.3 so verses in a line never touch the next one.
- The longest verses are 14 em wide (Russian, 17). Allow half an em more, or a verse is cut off or its reference splits.
- Mac text views keep a verse whole when a line wraps, and may wrap up to an em early before punctuation. Chromium can split a reference across two lines at some column widths, a range of about 12 px.
- On ordinary (1x) screens, Chromium draws verses up to about 256 px wide lighter than wider ones.
- Sixteen verses that the Berean Standard Bible leaves out of its main text, such as `Matthew 17:21`, open as its footnote. In Hebrew and Greek those sixteen and `Nehemiah 7:68` show only the reference, as does one verse in French. Six Russian verses have no English number and cannot be opened.

**Safari**
- Safari measures `John` and `3:16` separately and reserves too little room (208 px of the 350 needed at 48 px), so a verse can run past the edge or stay a reference. No CSS setting tried helped. Type `Phil4:13` or use a no-break space.
- First words keep about a quarter em of gap per space. Negative `word-spacing` removes it.
- On iPhone, an animated or separately layered verse is clipped. `padding: 2em 0` fixes it.

**Apps and text**
- On a Mac, Keynote and apps that use the system's own text views open verses once the type is large enough. No other app has been tried.
- Copying from Chromium, WebKit and Mac text views gives the reference; copying from a PDF gives scrambled characters.
- Screen readers are untested.

## Sources

- English: Berean Standard Bible, headings left out. Hebrew, Aramaic and Greek: the [Berean](https://berean.bible) translation tables, under BSB verse numbers. The Greek has no punctuation.
- Spanish, French, German, Russian and Arabic: [bible.helloao.org](https://bible.helloao.org). If a file changes or disappears, the build uses the copies in the [`sources-1` release](https://github.com/hzoo/bible-font/releases/tag/sources-1).
- Chinese: the 1919 text, punctuated as printed, from the [church app](https://github.com/New-York-Chinese-Seventh-day-Adventist/sda-church-app/blob/2b8bd990ebbfe76b7e463bcad1421671d9754c05/docs/rights-records/cuv-1919-2026-10-27/README.md) that checked it against three other copies. The translators' notes are left out. Many Union Version files online are the 1988 edition, whose publisher claims copyright.
- Japanese: the classical Bungo-yaku from [bible.helloao.org](https://bible.helloao.org), without its furigana. Two verses it cuts short and about 150 plainly misread characters are corrected, many against [Wikisource](https://ja.wikisource.org/wiki/明治元訳旧約聖書); neither copy has been checked against a printed Bible. The New Testament marks 15 verses 〔なし〕, meaning it has no such verse.

Plain typing errors in those files, such as missing spaces, are corrected in `font/languages.py`.

## Licence

The code is MIT: see `LICENSE`. The font files are under the [SIL Open Font License 1.1](https://openfontlicense.org): use, share and change them, but do not sell them by themselves. Their letters come from Gelasio, Gentium Plus, Noto Serif Hebrew, PT Serif, Noto Serif SC, Noto Serif CJK JP and Amiri, whose notices are in `font/licenses/` and inside each font. The Bible texts are public domain. If you change the Berean wording, its publisher asks that you not call it Berean.
