# Historical sources for B03

## Wichmann 1936

The [Finno-Ugrian Society catalogue](https://www.sgr.fi/fi/items/show/451) identifies the 1936 edition, edited by Bálint Csűry and Artturi Kannisto, and links to the National Library of Finland. It combines the Moldavian Northern dictionary and Hétfalu material, with a separate Northern text section. A [contemporary review](https://real-j.mtak.hu/19371/2/EM_1937_42_2_.pdf) describes the two collections. Keep the sections and explicit place labels distinct.

The [library record](https://fennougrica.kansalliskirjasto.fi/handle/10024/89822) indexes a 73.12 MB PDF and a 203.9 MB ZIP. The browser displayed a security verification page. No bypass or bulk download was attempted. The PDF text layer, exact page ranges and scan reuse terms remain unverified. The [library's digitised collections guidance](https://kansalliskirjasto.finna.fi/Content/digi?lng=en-gb) distinguishes public domain materials from materials subject to license terms.

Wichmann died in 1932, as documented by [Finnish National Biography](https://kansallisbiografia.fi/kansallisbiografia/henkilo/3686). [Kannisto died in 1943](https://375humanistia.helsinki.fi/en/humanists/artturi-kannisto); Csűry died in 1941. The ordinary life plus 70 year term in [Finnish law](https://www.finlex.fi/fi/lainsaadanto/1961/404) has elapsed for these named contributors. This assessment concerns the original edition. Separate contributions, scan conditions and applicable jurisdictions still need review before release. No scan or text was downloaded from this route.

## Wichmann 1907

The [original article](https://epa.oszk.hu/04100/04182/00119/pdf/EPA04182_nyelvtudomanyi_kozlemenyek_1907_3.pdf) in Nyelvtudományi Közlemények 37, pp. 149–163, contains explicit place labeled lexical examples. The indexed text on printed p. 160 gives three candidate Szabófalva forms with Hungarian glosses. The labels for Zsósz and Kal. are excluded. The original scan was downloaded from the OSZK article URL and printed page 160 was rendered locally. Visual comparison confirmed two OCR spellings and found a missing macron and a subscript mark in the second. The corrected Unicode rendering uses a combining circumflex below and macron above. The scan is the authority for the phonetic mark. All three are explicit Szabófalva lexical examples. No German gloss translation was needed for this sample. The article is not a continuous text source.

The original article predates 1932 and its author died that year. The ordinary term has elapsed. The [OSZK website notice](https://oszk.hu/adatvedelem) reserves rights in website content generally. A scan specific reuse statement was not found. The local sample contains only short lexical observations for research review. No scan images or full OCR are redistributed. The local scan SHA-256 is `2d229562da1714fcc91ce7862c89e364f41627f1774c604ac7ab48348e36715e`. Record archive conditions and rights for each use. The owner permits internal research acquisition with unverified reuse rights, subject to access controls and source terms.

## Continuous text lead

The [1907 bibliography](https://kjnt.ro/csangobibliografia/?ev=1907) lists Júlia Hermann Wichmann's account of customs. A [bibliographic reference](https://real-j.mtak.hu/29311/1/Ethnographia_2022_1.pdf) identifies Szabófalva and pp. 287–294. The author died in 1974 according to [biographical information](https://en.wikipedia.org/wiki/Yrj%C3%B6_Wichmann). The ordinary life plus 70 year term may run through 2044. No permission was established for the article's continuous prose. No passages were extracted from this lead. The 1936 text section remains a candidate when accessible.

## Registry decisions

For both Wichmann sources, public catalogue or search visibility is established. Collection, storage of complete scans, training, evaluation, external processing, data distribution, derivative distribution and weight distribution remain unknown pending source specific review. The 1907 sample is a local review artifact only. The 1936 dictionary includes material outside the target dialect. No full source release is approved.

The following source registry entry records the 1907 candidate using A02 version 1.0.0. Rights evidence links point to the discussion above and do not grant permission.

```json
{
  "id": "wichmann-1907-nyk",
  "schema_version": "1.0.0",
  "source_locator": "https://epa.oszk.hu/04100/04182/00119/pdf/EPA04182_nyelvtudomanyi_kozlemenyek_1907_3.pdf",
  "rights": {
    "collect": {"value": "unknown", "evidence": null, "evidence_date": null},
    "store": {"value": "unknown", "evidence": null, "evidence_date": null},
    "train": {"value": "unknown", "evidence": null, "evidence_date": null},
    "evaluate": {"value": "unknown", "evidence": null, "evidence_date": null},
    "external_process": {"value": "unknown", "evidence": null, "evidence_date": null},
    "distribute_data": {"value": "unknown", "evidence": null, "evidence_date": null},
    "distribute_derivatives": {"value": "unknown", "evidence": null, "evidence_date": null},
    "distribute_weights": {"value": "unknown", "evidence": null, "evidence_date": null}
  }
}
```

## Reproduction

The offline parser accepts a manually transcribed UTF-8 TSV with columns `page`, `place`, `form`, `gloss`, `gloss_language` and `confidence`. It accepts only the explicit `Szab.` label used in the 1907 article. It preserves the input form in the annotation and uses NFC for contract fields. Glosses remain in their stated language. Duplicate forms are flagged and counted for review. All outputs have uncertain quality and unknown provenance until a reviewer checks the scan.

Run `python -m csango_llm.data.connectors.historical.parse INPUT.tsv artifacts/OUTPUT --source-id wichmann-1907-nyk` with `src` on the Python path. The manifest includes input and output SHA-256, counts and rejection reasons. Keep input and output in ignored `artifacts/`. Preserve rights metadata for internal research and review each downstream use separately.

## Beke 1961 supplement

The [OSZK scan](https://epa.oszk.hu/02200/02298/00007/pdf/EPA02298_MNyJ_1961.pdf) of Beke Ödön, *A moldvai északi csángó szótárhoz*, Magyar Nyelvjárások VII, printed p. 190, was inspected visually. Scan SHA-256 is `ad2bd530d85cbb607e1727898503d1164984520d8cc698f1d09d4d7cc51cdec6`. The PDF page index is 191 (zero based). Beke cites specific pages and text numbers in Wichmann's Northern dictionary and states that he recasts the notation for readability. The local extraction therefore records secondary readings, with the original references and no inferred village. Nine forms represent eight headword groups. Five provisional text segments include verse, proverbs and an example clause. The original 1936 pages remain unverified.

Internal research acquisition is permitted by the owner where reuse rights are unverified. Keep source rights factual and unknown where evidence is absent. Public redistribution, training, evaluation and external processing remain separate decisions. The local files are for internal review only. The earlier 1907 sample is preserved unchanged.
